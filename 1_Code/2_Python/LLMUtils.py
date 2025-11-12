from   transformers import AutoTokenizer
from   pydantic     import BaseModel
import ollama
import tiktoken
import openai
import json
import os

##### OLLAMA API ######
# Interface for interacting with the Ollama API
class OllamaInterface:
    # Fields
    model           = None
    client          = None
    contextWindow   = None

    # Initialize the OllamaInterface with a specified model
    def __init__(self, model='llama3.1', contextWindow = 128000):  
        # Create an Ollama client using the server address from environment variables
        self.client = ollama.Client(host=os.environ["OLLAMA_SERVER"])

        # Set the model to be used
        self.model          = model
        self.contextWindow  = contextWindow

    # Send a simple request to the Ollama API and return the response message
    def sendRequest(self, prompt):
        response = self.client.chat(
            model       = self.model, 
            messages    = [{'role': 'user', 'content': prompt}]
        )
        # Return the content of the response message
        return response['message']['content']

    # Create a conversation and send multiple messages
    def createConversation(self):
        return OllamaConversation(self.client, self.model)
    
    def createConversationWithOutputSchema(self, schemaModel: BaseModel):
        return OllamaConversationWithOutputSchema(self.client, self.model, schemaModel)


# Class to handle a conversation with the Ollama API
class OllamaConversation:
    def __init__(self, client, model):
        self.client     = client
        self.model      = model
        self.messages   = []

    # Send a message and get a reply
    def sendMessage(self, prompt):
        self.messages.append({'role': 'user', 'content': prompt})
        response = self.client.chat(
            model=self.model, messages=self.messages
        )
        reply = response['message']['content']
        self.messages.append({'role': 'assistant', 'content': reply})
        return reply

    # Get the full list of messages in the conversation
    def getMessagesHistory(self):
        return self.messages

    # Get the last available reply from the LLM
    def getLastReply(self):
        for message in reversed(self.messages):
            if message['role'] == 'assistant':
                return message['content']
        return None

# Class to handle a conversation with the Ollama API with structured output using Pydantic schema
class OllamaConversationWithOutputSchema:
    def __init__(self, client, model, schemaModel: BaseModel):
        self.client         = client
        self.model          = model
        self.schemaModel    = schemaModel
        self.messages       = []


    def sendMessage(self, prompt):
        self.messages.append({'role': 'user', 'content': prompt})

        # Send request with schema enforcement
        response = self.client.chat(
            model       = self.model,
            messages    = self.messages,
            format      = self.schemaModel.model_json_schema()
        )

        # Extract raw reply
        rawReply = response['message']['content']

        # Store raw message for conversation history
        self.messages.append({'role': 'assistant', 'content': rawReply})

        # Return
        return rawReply

    def getMessagesHistory(self):
        return self.messages

    def getLastReply(self):
        for message in reversed(self.messages):
            if message['role'] == 'assistant':
                return message['content']
        return None

# Tokenizer for the Llama model
class OllamaTokenizer:
    def __init__(self, model):
        # Llama family
        if "llama" in model.lower():
            self.tokenizer = AutoTokenizer.from_pretrained("meta-llama/Llama-3.1-8B-Instruct")
        # Gemma family
        elif "gemma" in model.lower():
            self.tokenizer = AutoTokenizer.from_pretrained("google/gemma-7b")
        # Phi family
        elif "phi" in model.lower():
            self.tokenizer = AutoTokenizer.from_pretrained("microsoft/Phi-4-mini-instruct")
        # Use llama just in case
        else:
            self.tokenizer = AutoTokenizer.from_pretrained("meta-llama/Llama-3.1-8B-Instruct")
    
    # Get the number of tokens in a given text
    def getNumTokens(self, text):
        # Tokenize the input text using the tokenizer
        tokens      = self.tokenizer(text)
        numTokens   = len(tokens['input_ids'])
        return numTokens

##### OPENAI API #####
# Interface for interacting with the OpenAI GPT API
class OpenAiInterface:
    # Fields
    openaiApiKey        = None
    model               = None
    pricing             = None
    client              = None
    contextWindow       = None

    # Initialize the OpenAiInterface with a specified model and pricing
    def __init__(self, model, pricing = 0.15, contextWindow = 128000):  
        # Get the OpenAI API key from environment variables
        self.openaiApiKey = os.environ["OPENAI_API_KEY"]

        # Create an OpenAI client using the API key
        self.client = openai.OpenAI(api_key=self.openaiApiKey)

        # Set the model and pricing to be used
        self.model          = model
        self.pricing        = pricing
        self.contextWindow  = contextWindow


    # Estimate the cost for a given string based on the number of tokens
    def getPriceForString(self, prompt):
        numTokens = self.getNumTokensFromString(prompt)
        price = numTokens / 1e6 * self.pricing
        return price

    # Send a request to the OpenAI API and return the response message
    def sendRequest(self, prompt):
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{
                "role": "user",
                "content": prompt,
            }]
        )
        # Return the content of the response message
        return response.choices[0].message.content
    
    # Create a conversation and send multiple messages
    def createConversation(self):
        return OpenAiConversation(self.client, self.model)

# Class to handle a conversation with the OpenAI GPT API
class OpenAiConversation:
    def __init__(self, client, model):
        self.client = client
        self.model = model
        self.messages = []

    # Send a message and get a reply
    def sendMessage(self, prompt):
        self.messages.append({'role': 'user', 'content': prompt})
        response = self.client.chat.completions.create(
                model=self.model,
                messages=self.messages
            )
        reply = response.choices[0].message.content
        self.messages.append({'role': 'assistant', 'content': reply})
        return reply

    # Get the full list of messages in the conversation
    def getMessages(self):
        return self.messages

    # Get the last available reply from the LLM
    def getLastReply(self):
        for message in reversed(self.messages):
                if message['role'] == 'assistant':
                    return message['content']
        return None

# Tokenizer for the OpenAi model
class OpenAiTokenizer:
    def __init__(self, encoder="cl100k_base"):
        self.encoder = encoder

    def getNumTokens(self, text):
        numTokens = len(tiktoken.get_encoding(self.encoder).encode(text))
        return numTokens

##### UTILITIES FUNCTIONS #####
# Utility function to extract JSON from a response string
def extractJson(response):
    jsonStart = response.find('{')
    jsonEnd   = response.rfind('}') + 1

    if jsonStart != -1 and jsonEnd != -1:
        jsonStr = response[jsonStart:jsonEnd]
        try:
            return json.loads(jsonStr)
        except json.JSONDecodeError:
            raise WrongOutputFormatException("Extracted string is not valid JSON")
    else:
        raise WrongOutputFormatException("No JSON found")

# Utility function to validate a JSON object against a schema (Only checks for keys)
def validateJsonAgainstSchema(jsonObj, expectedSchema):
    if not isinstance(jsonObj, dict):
        raise WrongOutputFormatException("JSON schema is not respected: Not a dictionary")
    
    for key in expectedSchema:
        if key not in jsonObj:
            raise WrongOutputFormatException("JSON schema is not respected: Missing key '{}'".format(key))

    return True

# Utility function to send a prompt to an LLM and retry if the output format is incorrect
def sendPromptAndRetry(prompt, llmInterface, retryPrompt, expectedSchema, expectedSchemaClass, maxRetries=2):

    # Old Way: Without prompt splitting
    if len(prompt) > llmInterface.contextWindow:
        raise PromptTooLongException("PROMPT_TOO_LONG")

    # Create a conversation
    if isinstance(llmInterface, OllamaInterface):
        # Models not supporting output schema
        if llmInterface.model in ['gpt-oss:20b']:
            conversation = llmInterface.createConversation()
        # Models supporting output schema
        else:
            conversation = llmInterface.createConversationWithOutputSchema(expectedSchemaClass)
    elif isinstance(llmInterface, OpenAiInterface):
        conversation = llmInterface.createConversation()
    else:
        conversation = llmInterface.createConversation()

    # PROMPT TOO LONG CHECK
    if len(prompt) > llmInterface.contextWindow:
        print("--- ❌ Prompt too long [{} > {}]...".format(len(prompt), llmInterface.contextWindow))
        print("--- 🔸 Trying to use PROMPT_SPLITTING...")

        # Split the prompt into chunks
        promptChunks = splitPrompt(prompt, llmInterface.contextWindow)
        numChunks    = len(promptChunks)
        print("--- 🔸 N. Chunks: {}".format(numChunks))

        # Send START signal
        startPrompt = PROMPT_SPLITTER_START.replace("{numChunks}", str(numChunks))
        print("--- 🔸 Sending START signal.")
        #print(startPrompt)
        conversation.sendMessage(startPrompt)

        # Send each chunk
        for i, chunk in enumerate(promptChunks):
            print("--- 🔸 Sending CHUNK [{}/{}]:".format(i+1, numChunks))
            
            llmResponse = conversation.sendMessage(chunk)
            print("--- 🔸 LLM Response: {}".format(llmResponse))
        
        # Send END signal
        endPrompt = PROMPT_SPLITTER_END.format(expectedSchema)
        print("--- 🔸 Sending END signal.") 
        #print(endPrompt)
        llmResponse = conversation.sendMessage(endPrompt)

        # Test purposes
        # print("--- 🔸 LLM Response: {}".format(llmResponse))

    # PROMPT LENGTH OK --> Normal Request
    else:
        # Send the first message
        llmResponse = conversation.sendMessage(prompt)

    # Extract JSON and validate
    for attempt in range(maxRetries):
        try:
            # Extract JSON from the response
            llmJsonResult = extractJson(llmResponse)

            # Validate JSON against schema
            validateJsonAgainstSchema(llmJsonResult, expectedSchema)
            # print("--- 🔸 Valid Format --> Result saved.")
            return llmJsonResult
        except WrongOutputFormatException as e:
            print("--- ⚠️ Exception: {}".format(str(e)))
            if attempt < maxRetries - 1:
                print("--- 🔻 Invalid Format --> Retrying...")
                llmResponse = conversation.sendMessage(retryPrompt)
            else:
                print("--- ❌ Invalid Format After Retry...")
                raise InvalidFormatAfterMaxRetriesException("INVALID_FORMAT_AFTER_MAX_RETRIES")
            


# Split prompt into fixed-size chunks with START/END markers
def splitPrompt(prompt, maxLength):

    # Calculate number of chunks needed
    totalLen  = len(prompt)
    numChunks = (totalLen + maxLength - 1000) // maxLength  # ceil division
    chunks    = []

    # Create chunks with START/END markers
    for i in range(numChunks):
        startIdx = i * maxLength
        endIdx = min(startIdx + maxLength, totalLen)
        partContent = prompt[startIdx:endIdx]
        chunk = (
            "[START PART {}/{}]\n"
            "{}\n"
            "[END PART {}/{}]".format(i+1, numChunks, partContent, i+1, numChunks)
        )
        chunks.append(chunk)

    return chunks


### Prompt Splitting###
PROMPT_SPLITTER_START = """
The total length of the content that I want to send you is too large to send in only one piece.
For sending you that content, I will follow this rule:

[START PART 1/{numChunks}]
this is the content of the part 1 out of {numChunks} in total
[END PART 1/{numChunks}]

Then you just answer: "Received part 1/{numChunks}"

And when I tell you "ALL PARTS SENT", then you can continue processing the data and answering my requests.
"""

PROMPT_SPLITTER_END = """
ALL_PARTS_SENT

Now only reply with the requested output format.
DO NOT INCLUDE ANY OTHER TEXT.

### Output Format ###
{}
"""

### Custom Exceptions ###
class PromptTooLongException(Exception):
    pass

class InvalidFormatAfterMaxRetriesException(Exception):
    pass

class WrongOutputFormatException(Exception):
    pass