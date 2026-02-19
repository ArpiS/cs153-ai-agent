import os
import json
import logging
from dotenv import load_dotenv, find_dotenv
from typing import List, Type
import requests, json

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_mistralai import ChatMistralAI
from langgraph.graph.state import CompiledGraph
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.tools import BaseTool
from langchain_core.rate_limiters import InMemoryRateLimiter

from pydantic import BaseModel, Field, ValidationError
from urllib.parse import quote_plus, urlencode
from igv_models import IGVModel

# Load environment variables
load_dotenv('.env')

# Load Mistral AI key from environment variable
MISTRAL_MODEL = os.getenv('MISTRAL_MODEL')
MISTRAL_API_KEY = os.getenv('MISTRAL_API_KEY')

rate_limiter = InMemoryRateLimiter(
    requests_per_second=0.5,
    check_every_n_seconds=0.1,
    max_bucket_size=10
)

prompt_str = """
You are an agent designed to design genomic browser track sessions. You will use IGV js. The following is information about how to use this:
            
At a basic level, you need to return a JSON object to represent the config for the browser.

First some information about the track types:
Track Type	| Description	| Associated File Formats
- annotation	| Non-quantitative genome annotations such as genes. This is the most generic track type.	| bed, gff, gff3, gtf, bedpe, and others
- wig	|Quantitative genomic data, such as ChIP peaks and alignment coverage.| wig, bigWig, bedGraph
- alignment|	Sequencing ead alignments.	|bam, cram
- variant	|Genomic variants.	|vcf
- seg|	Segmented copy number data.	|seg
- mut	|Mutation data, primarily from cancer studies.	|maf, mut
- interact	|Arcs representing associations or interactions between 2 genomic - loci.	|bedpe, interact, bigInteract
- gwas	|Genome wide association data (manhattan plots)|	gwas, bed
- arc	|RNA secondary structure	|bp, bed
- junction	|RNA splice junctions	|bed

Now, generally you can specify like:

```
{{
    genome: "hg38",
    locus: "chr8:127,736,588-127,739,371",
    tracks: [
        {{
            "name": "$trackName",
            "url": "$trackURL",
            "indexURL": "$trackIndexURL",
            "format": "cram"
        }}
    ]
}}
```

To specify no tracks, leave it as an empty list.

The visualization task is now specified below. Only output the JSON object for the IGV visualization configuration. Do not output any other information.

If you do not have enough information to construct the visualization, you should output a rejection message instead.
"""

class IGVConstructorResponse(BaseModel):
    config: str
    rejection_message: str

def igv_config_constructor(model, api_key) -> CompiledGraph:
    llm = ChatMistralAI(model=MISTRAL_MODEL, api_key=MISTRAL_API_KEY, rate_limiter=rate_limiter)
    prompt = ChatPromptTemplate.from_messages([
        ("system", prompt_str),
        MessagesPlaceholder(variable_name="messages"),
    ])
    return prompt | llm.with_structured_output(IGVConstructorResponse)

class ConstructGenomeBrowserVisualizationInput(BaseModel):
    visualization_description: str = Field(
        description="Description of the visualization to be constructed, including the genome, locus to focus on, and tracks to display and tracks to display if any. Each track should include at a minimum the track data url and type."
    )

class ConstructGenomeBrowserVisualizationTool(BaseTool):
    name: str = "ConstructGenomeBrowserVisualization"
    description: str = "Use this tool to construct a genome browser visualization using IGV.js. All information needed to construct the visualization should be provided in the visualization description."
    args_schema: Type[BaseModel] = ConstructGenomeBrowserVisualizationInput
    response_metadata: dict[str, str] = {"display": "igv"}

    def _run(self, visualization_description: str):
        valid = False
        attempt = 0
        messages = [HumanMessage(content=visualization_description)]
        while not valid and attempt < 3:
            res = igv_config_constructor(model=MISTRAL_MODEL).invoke(
                {"messages": messages})
            if res.config:
                try:
                    IGVModel.model_validate(json.loads(res.config))
                    return res.config
                except ValidationError as e:
                    messages.append(HumanMessage(
                        content=f"You failed to provide a valid IGV configuration. The error was: {e}"))
            else:
                return res.rejection_message
            attempt += 1
        return "Failed to construct a valid IGV configuration after 3 attempts."

    def _arun(self, visualization_description: str):
        raise NotImplementedError("This tool does not support async execution")

class SearchEncodeSamplesInput(BaseModel):
    search_term: str = Field(
        description="The query to search the ENCODE database for samples."
    )
    file_type: str = Field(
        description="The type of file to search for in the ENCODE database. Options: 'bed', 'bam', 'bigWig'"
    )
    assay_types: List[str] = Field(description="The type of assay to search for in the ENCODE database. Options: 'Histone ChIP-seq', 'total RNA-seq', 'polyA plus RNA-seq', 'ATAC-seq', 'TF ChIP-seq', 'DNASE-seq'")

class SearchEncodeSamplesTool(BaseTool):
    name: str = "SearchEncodeSamples"
    description: str = "Search the ENCODE database for samples based on the provided query."
    args_schema: Type[BaseModel] = SearchEncodeSamplesInput
    response_metadata: dict[str, str] = {"display": "table"}

    def _run(self, search_term: str, file_type: str, assay_types: List[str]):
        base_url = "https://www.encodeproject.org/search/?type=File&status=released"
        assay_query_params = [('assay_title', assay) for assay in assay_types]
        assay_query_str = urlencode(assay_query_params, doseq=True, quote_via=quote_plus)
        search_term_str = urlencode({'searchTerm': search_term}, quote_via=quote_plus)
        file_type_str = urlencode({'file_format': file_type}, quote_via=quote_plus)
        url = f"{base_url}&{search_term_str}&{file_type_str}&{assay_query_str}"
        print(url)
        headers = {'accept': 'application/json'}
        response = requests.get(url, headers=headers)
        data = response.json()
        def parse_encode_file_graph_item(item):
            return {
                "id": item["accession"],
                "description": item["simple_biosample_summary"],
                "url": "https://www.encodeproject.org" + item["href"],
            }
        return [parse_encode_file_graph_item(item) for item in data["@graph"]]
        
visualization_tools = [ConstructGenomeBrowserVisualizationTool(), SearchEncodeSamplesTool()]