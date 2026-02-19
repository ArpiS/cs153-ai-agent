import os
import json
import asyncio
from igv_models import IGVModel
from dotenv import load_dotenv, find_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from igv_constructor_agent import igv_config_constructor, ConstructGenomeBrowserVisualizationTool
from mistral_agent import MistralAIAgent
from langchain_core.messages import HumanMessage
from pydantic import ValidationError

# Load environment variables
load_dotenv('.env')

app = Flask(__name__)
CORS(app)

port = 3001

# Initialize IGV constructor and Mistral agent
MISTRAL_MODEL = os.getenv('MISTRAL_MODEL')
MISTRAL_API_KEY = os.getenv('MISTRAL_API_KEY')
igv_agent = igv_config_constructor(model=MISTRAL_MODEL, api_key=MISTRAL_API_KEY)
mistral_agent = MistralAIAgent(model=MISTRAL_MODEL, api_key=MISTRAL_API_KEY)

@app.route('/construct_igv', methods=['POST'])
def construct_igv():
    try:
        data = request.json
        visualization_description = data.get('visualization_description')
        if not visualization_description:
            return jsonify({"error": "No visualization description provided"}), 400
        
        valid = False
        attempt = 0
        while not valid and attempt < 3:
            res = igv_agent.invoke({"messages": [HumanMessage(content=visualization_description)]})
            if res.config:
                try:
                    IGVModel.model_validate(json.loads(res.config))
                    return jsonify({"response": res.config})
                except ValidationError as e:
                    messages.append(HumanMessage(
                        content=f"You failed to provide a valid IGV configuration. The error was: {e}"))
            else:
                return jsonify({"response": res.rejection_message})
            attempt += 1
        return jsonify({"error": "Failed to construct a valid IGV configuration after 3 attempts."}), 400
    except Exception as e:
        print(f'Error in /construct_igv: {e}')
        return jsonify({"error": f"Failed to construct IGV {e}"}), 500

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        query = data.get('query')
        if not query:
            return jsonify({"error": "No query provided"}), 400

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        response = loop.run_until_complete(mistral_agent.run(query))
        return jsonify({"response": response["messages"][-1].content})
    except Exception as e:
        print('Error in /chat:', e)
        return jsonify({"error": f"Failed to process chat request {e}"}), 500

if __name__ == '__main__':
    # Use asyncio.run to include Flask's asynchronous run loop
    loop = asyncio.get_event_loop()
    app.run(port=port)