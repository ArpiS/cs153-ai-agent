import os
import aiohttp
import asyncio
from dotenv import load_dotenv, find_dotenv
from langchain_mistralai import ChatMistralAI
from langchain.schema import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent
import logging
from langchain_core.rate_limiters import InMemoryRateLimiter
from pydantic import BaseModel, Field
from typing import List
from urllib.parse import quote_plus, urlencode
from langgraph.checkpoint.memory import MemorySaver

# Load environment variables
load_dotenv('.env')
logger = logging.getLogger("mistral_agent")

# Load Mistral AI key from environment variable
MISTRAL_MODEL = os.getenv('MISTRAL_MODEL')
MISTRAL_API_KEY = os.getenv('MISTRAL_API_KEY')

rate_limiter = InMemoryRateLimiter(
    requests_per_second=0.5,  # <-- Super slow! We can only make a request once every 10 seconds!!
    check_every_n_seconds=0.1,  # Wake up every 100 ms to check whether allowed to make a request,
    max_bucket_size=10,  # Controls the maximum burst size.
)

class SearchEncodeSamplesInput(BaseModel):
    search_term: str = Field(
        description="The query to search the ENCODE database for samples."
    )
    file_type: str = Field(
        description="The type of file to search for in the ENCODE database. Options: 'bed', 'bam', 'bigWig'"
    )
    species_type: str = Field(
        description="The species to search for in the ENCODE database. Options: 'human', 'mouse'"
    )
    assay_types: List[str] = Field(description="The type of assay to search for in the ENCODE database. Options: 'Histone ChIP-seq', 'total RNA-seq', 'polyA plus RNA-seq', 'ATAC-seq', 'TF ChIP-seq', 'DNASE-seq'")

### Step 1: Convert User Query into an ENCODE API Search Query
async def generate_encode_query(llm, user_query):
    messages = [
        SystemMessage(content="Convert the following user query into a structured JSON ENCODE API search query."),
        HumanMessage(content=user_query)
    ]
    response = await llm.with_structured_output(SearchEncodeSamplesInput).ainvoke(messages)
    logger.info(f"llm response: {response}")

    return response
    
### Step 2: Query ENCODE API
async def search_encode(structured_query: SearchEncodeSamplesInput):
    base_url = "https://www.encodeproject.org/search/?type=File&status=released"
    species_dict = {"human" : "Homo sapiens", "mouse" : "Mus musculus"}
    species_str = urlencode({'replicates.library.biosample.donor.organism.scientific_name': species_dict[structured_query.species_type.lower()]}, quote_via=quote_plus)
    assay_query_params = [('assay_title', assay) for assay in structured_query.assay_types]
    assay_query_str = urlencode(assay_query_params, doseq=True, quote_via=quote_plus)
    search_term_str = urlencode({'searchTerm': structured_query.search_term}, quote_via=quote_plus)
    file_type_str = urlencode({'file_format': structured_query.file_type}, quote_via=quote_plus)
    url = f"{base_url}&{search_term_str}&{file_type_str}&{assay_query_str}&limit=3"
    logger.info(f"url: {url}")

    headers = {"Accept": "application/json"}
 
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as response:
            if response.status == 200:
                data = await response.json()
                return data["@graph"] 
            return None

### Step 3: Summarize ENCODE Results using Mistral AI
async def summarize_results(llm, results):
    if not results:
        return "No relevant ENCODE data found."
    
    logger.info(f"results: {results}")

    context = "\n".join([f"{r['accession']}: {r.get('simple_biosample_summary', 'No description')}" for r in results])
    logger.info(f"context: {context}")
    messages = [
        SystemMessage(content="Summarize the following ENCODE search results:"),
        HumanMessage(content=context)
    ]
    
    response = await llm.ainvoke(messages)
    return response.content

@tool
async def encode_search_tool(query):
    """Searches the ENCODE database based on a user query and returns a summary of the results."""
    llm = ChatMistralAI(model=MISTRAL_MODEL, mistral_api_key=MISTRAL_API_KEY, rate_limiter=rate_limiter)
    structured_query = await generate_encode_query(llm, query)
    results = await search_encode(structured_query)
    return results #await summarize_results(llm, results)

class MistralAIAgent:
    def __init__(self, model, api_key):
        self.llm = ChatMistralAI(model=model, mistral_api_key=api_key, rate_limiter=rate_limiter)
        tools = [encode_search_tool]
        checkpointer = MemorySaver()
        self.graph = create_react_agent(self.llm, tools=tools, checkpointer=checkpointer)

    ### Run the agent
    async def run(self, query):
        config = {"configurable": {"thread_id": "1"}}
        inputs = {"messages": [("user", query)]}
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        response = await self.graph.ainvoke(inputs, config)
        return response