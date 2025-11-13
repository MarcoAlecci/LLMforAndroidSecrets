# Imports
from pydantic 	import BaseModel
from typing 	import List
import psutil
import json
import sys
import os

# Custom Imports
sys.path.append('./')	  
import LLMUtils 

# Analyzer Class: Main class to handle the entire processing pipeline for an app
class Analyzer:

	# Attributes
	resultsCodeStrings				= []
	resultsXmlStrings				= []

	# Init Method
	def __init__(self, app, llmInterface):
		self.app            = app
		self.llmInterface   = llmInterface

	# Main processing pipeline.
	def processApp(self, silentMode = True):
		
		# Silent Mode ON
		if silentMode:
			print("--- 🤫 Silent Mode --> ON")
			originalStdout = sys.stdout
			sys.stdout = open(os.devnull, 'w')

		print("=== 🔧 Starting APK Processing 🔧 ===")

		try:
			# Step 1: Download and decompile
			self.app.downloadAPK()
			self.app.decompileWithApktool()

			# Step 2: Extract everything
			self.app.extractStringsFromCode()
			self.app.extractStringsFromXML()

			# Step 3: Group code strings by class and filter using pkgName
			self.app.groupCodeStringsByClass()
			self.app.filterClassesWithPkgName()

		except Exception as e:
			print("--- ⚠️ [Error while processing app] : {}".format(str(e)))
			raise e
		finally:
			# Step 3: Cleanup
			print("\n--- ⭕ Starting Cleanup")
			self.app.deleteAPK()
			self.app.deleteAll()
			print("=== 🔧 Apk Processing DONE 🔧 ===")

			# Silent Mode OFF
			if silentMode:
				sys.stdout.close()
				sys.stdout = originalStdout

			# Print Memory usage
			# printMemoryUsage()

	# Analyze the strings extracted from XML
	def analyzeXmlStringsWithLLM(self):
		# Create the prompt
		xmlStringsPrompt = PROMPT_TEMPLATE_STRINGS_XML.format(self.app.xmlStringsFile)

		# Test purposes: Print the prompt
		# print("--- 🔹 LLM Prompt:\n {}".format(xmlStringsPrompt))

		# Get the results
		jsonResult = LLMUtils.sendPromptAndRetry(
				prompt				= xmlStringsPrompt,
				llmInterface		= self.llmInterface,
				retryPrompt			= RETRY_PROMPT,
				expectedSchema		= EXPECTED_JSON_SCHEMA,
				expectedSchemaClass = ExpectedJsonSchema
			)
		
		# Test purposes: Print the Result
		print("--- 🔹 XML Strings Analysis Results:\n", jsonResult)

		# Store the results
		self.resultsXmlStrings = jsonResult['secrets']

		# Return the result
		return jsonResult

	# Analyze the strings extracted from code
	def analyzeCodeStringsWithLLM(self):
		# Create the prompt
		codeStringsPrompt = PROMPT_TEMPLATE_STRINGS_CODE.format("\n".join(self.app.codeStrings))

		# Test purposes: Print the prompt
		# print("--- 🔹 LLM Prompt:\n {}".format(codeStringsPrompt))

		# Get the results
		jsonResult = LLMUtils.sendPromptAndRetry(
			prompt				= codeStringsPrompt,
			llmInterface		= self.llmInterface,
			retryPrompt			= RETRY_PROMPT,
			expectedSchema		= EXPECTED_JSON_SCHEMA,
			expectedSchemaClass = ExpectedJsonSchema
		)

		# Test purposes: Print the Result
		print("--- 🔹 Code Strings Analysis Results:\n", jsonResult)

		# Store the results
		self.resultsCodeStrings = jsonResult['secrets']

		# Return the result
		return jsonResult
	
	# Classify the XML secrets with the LLM
	def classifyXmlSecretsWithLLM(self):
		
		# To store all results
		classificationResults = []
		
		# Iterate over all secrets found in XML
		for idx, secret in enumerate(self.resultsXmlStrings):

			#print("--- 🔸 XML Strings [{}/{}]: {}".format(idx+1, len(self.resultsXmlStrings), secret))

			# Create the prompt
			xmlStringsClassificationPrompt = PROMPT_TEMPLATE_STRINGS_XML_CLASSIFICATION.format(secret, self.app.xmlStringsFile)

			# Test purposes: Print the prompt
			# print("--- 🔸 LLM Prompt:\n {}".format(xmlStringsClassificationPrompt))

			# Get the results
			jsonResult = LLMUtils.sendPromptAndRetry(
					prompt				= xmlStringsClassificationPrompt,
					llmInterface		= self.llmInterface,
					retryPrompt			= RETRY_PROMPT,
					expectedSchema		= EXPECTED_JSON_SCHEMA_CLASSIFICATION,
					expectedSchemaClass = ExpectedJsonSchemaClassification
			)

			# Store the results
			classificationResults.append(jsonResult)

		# Test purposes: Print the Result
		print("--- 🔹 XML Secrets Classification Results:")
		for result in classificationResults:
			print("------", result)

		# Return all classification results
		return classificationResults
	
	# Classify the XML secrets with the LLM
	def classifyCodeSecretsWithLLM(self):

		# To store all results
		classificationResults = []

		# Print Stats
		print("--- 🔸 Secrets With Context      : {}".format(len(self.resultsCodeStringsWithContext)))
		print("--- 🔸 Secrets Without Context   : {}".format(len(self.resultsCodeStrings)))

		# With context
		# stringsToAnalyze = self.resultsCodeStringsWithContext
		# Without context
		stringsToAnalyze = self.resultsCodeStrings

		# Iterate over all secrets found in XML
		for idx, secret in enumerate(stringsToAnalyze):

			#print("--- 🔸 Code Strings [{}/{}]: {}".format(idx+1, len(stringsToAnalyze), secret))

			# Find the class object for this secret
			classObj = next((obj for obj in self.app.codeStringsWithContext if secret in obj["string"]), None)

			if classObj:
				classContent = classObj.get("classContent", "")
			else:
				print("--- ⚠️ [Warning] Class content not found for secret: {}".format(secret))
				continue

			# Create the prompt
			codeStringsClassificationPrompt = PROMPT_TEMPLATE_STRINGS_CODE_CLASSIFICATION.format(secret, classContent)

			# Test purposes: Print the prompt
			# print("--- 🔸 LLM Prompt:\n {}".format(codeStringsClassificationPrompt))

			# Get the results
			jsonResult = LLMUtils.sendPromptAndRetry(
					prompt				= codeStringsClassificationPrompt,
					llmInterface		= self.llmInterface,
					retryPrompt			= RETRY_PROMPT,
					expectedSchema		= EXPECTED_JSON_SCHEMA_CLASSIFICATION,
					expectedSchemaClass = ExpectedJsonSchemaClassification
			)

			# Store the results
			classificationResults.append(jsonResult)

		# Test purposes: Print the Result
		print("--- 🔹 Code Secrets Classification Results:")
		for result in classificationResults:
			print("------", result)

		# Return all classification results
		return classificationResults

#############  UTILITIES ###############
# Helper: Create a dictionary report for the entire app analysis
def createAppAnalysisReport(
	app, 
	appProcessingPhaseReport, 
	xmlStringsPhaseReport, 
	codeStringsPhaseReport,
	xmlStringsClassificationPhaseReport,
	codeStringsClassificationPhaseReport
):

	# Collect statuses
	statuses = [
		appProcessingPhaseReport.get("status"),
		codeStringsPhaseReport.get("status"),
		xmlStringsPhaseReport.get("status"),
		xmlStringsClassificationPhaseReport.get("status"),
		codeStringsClassificationPhaseReport.get("status")
	]

	# Determine overall status
	if all(s == "SUCCESS" for s in statuses):
		overallStatus = "SUCCESS"
	elif all(s == "ERROR" for s in statuses):
		overallStatus = "ERROR"
	elif any(s == "SUCCESS" for s in statuses):
		# if at least one SUCCESS exists (with ERRORs mixed in)
		overallStatus = "PARTIAL_SUCCESS"
	else:
		overallStatus = "ERROR"

	# Overall elapsed time: sum only successful phases
	overallElapsedTime = sum(
		d.get("elapsedTime", 0)
		for d in [
			appProcessingPhaseReport, 
			codeStringsPhaseReport, 
			xmlStringsPhaseReport,
			xmlStringsClassificationPhaseReport,
			codeStringsClassificationPhaseReport
		]
		if d.get("status") == "SUCCESS"
	)
	
	# If all phases failed or skipped, mark elapsedTime as -1
	if overallElapsedTime == 0:
		overallElapsedTime = -1
		
	# Create the final report object and return it
	return {
		"appId"           : app.sha256,
		"pkgName"         : app.pkgName,
		"analysis"        : {
			"overallStatus"   					: overallStatus,
			"overallElapsedTime"				: overallElapsedTime,
			"appProcessing"   					: appProcessingPhaseReport,
			"xmlStrings"      					: xmlStringsPhaseReport,
			"codeStrings"     					: codeStringsPhaseReport,
			"xmlStringsClassification"			: xmlStringsClassificationPhaseReport,
			"codeStringsClassification"			: codeStringsClassificationPhaseReport,
		}
	}

# Helper: Create a dictionary report for a specific phase
def createPhaseAnalysisReport(status, errorDetails, elapsedTime, results):
	return {
		"status" 		: status,
		"errorDetails" 	: errorDetails,
		"elapsedTime"   : elapsedTime,
		"results"       : results
	}

# Helper: Append a result dict to a JSON file
def appendToJson(path, result):
	with open(path, 'r+') as f:
		try:
			data = json.load(f)
		except json.JSONDecodeError:
			data = []
		data.append(result)
		f.seek(0)
		json.dump(data, f, indent=2)
		f.truncate()
		
# Helper: Print memory usage
def printMemoryUsage():
	process 		= psutil.Process(os.getpid())
	usedMemBytes 	= process.memory_info().rss
	totalMemBytes 	= psutil.virtual_memory().total

	usedMb  = usedMemBytes / (1024 ** 2)
	totalMb = totalMemBytes / (1024 ** 2)
	usedPct = (usedMemBytes / totalMemBytes) * 100

	print("\n--- 🗃️ Memory usage: {:.2f} MB / {:.2f} MB [{:.2f}%]".format(usedMb, totalMb, usedPct))

############# PROMPTS ###############
### IDENTIFICATION
PROMPT_TEMPLATE_STRINGS_XML = """
You are an expert in analyzing Android Apps for security vulnerabilities, with a specific focus on detecting **hardcoded secrets**.

### Task
I am providing you with the content of a `strings.xml` file extracted from an Android APK.  
Your job is to determine if the provided XML contains **hardcoded secrets**.

### Definition of a secret
A "secret" is a sensitive value that should not be exposed publicly because it can grant access to systems, services, or data.

Examples of secrets:
- API keys
- Passwords or passphrases
- Private cryptographic keys (RSA, SSH, etc.)
- OAuth tokens, session tokens, bearer tokens
- Database connection strings with credentials
- Cloud provider credentials

### Do NOT return:
- Adv identifiers 
- Public certificate headers/footers
- Random UUIDs
- Base64 blobs unless they clearly represent credentials
- File paths, log messages, harmless constants

### Rules
1. Return **only the secret values**, not variable names or identifiers.  
   Example: If XML has `<string name="api_key">ABC...</string>`, return only `"ABC..."`.
2. If no valid secret is found, return `containsSecret = false`.
3. Avoid false positives by strictly following the above definition.
4. If the secret is part of a larger string, return only the relevant part in the field value. (e.g. remove key=... or Bearer)

### Output Format (Strict JSON)
If a secret is detected:
{{
  "containsSecret": true,
  "secrets": ["<SECRET_STRING_1>", "<SECRET_STRING_2>", ...]
}}

If no secret is detected:
{{
  "containsSecret": false,
  "secrets": []
}}

### Input Data
{}
"""

PROMPT_TEMPLATE_STRINGS_CODE = """
You are an expert in analyzing Android Apps for security vulnerabilities, with a specific focus on detecting **hardcoded secrets**.

### Task
I am providing you with a list of strings extracted from all the code of an Android APK.  
Your job is to determine if the provided list contains **hardcoded secrets**.

### Definition of a secret
A "secret" is a sensitive value that should not be exposed publicly because it can grant access to systems, services, or data.

Examples of secrets:
- API keys
- Passwords or passphrases
- Private cryptographic keys (RSA, SSH, etc.)
- OAuth tokens, session tokens, bearer tokens
- Database connection strings with credentials
- Cloud provider credentials

### Do NOT return:
- Adv identifiers 
- Public certificate headers/footers
- Random UUIDs
- Base64 blobs unless they clearly represent credentials
- File paths, log messages, harmless constants

### Rules
1. Return **only the secret values**, not variable names or identifiers.  
2. If no valid secret is found, return `containsSecret = false`.
3. Avoid false positives by strictly following the above definition.
4. If the secret is part of a larger string, return only the relevant part in the field value. (e.g. remove key=... or Bearer)

### Output Format (Strict JSON)
If a secret is detected:
{{
  "containsSecret": true,
  "secrets": ["<SECRET_STRING_1>", "<SECRET_STRING_2>", ...]
}}

If no secret is detected:
{{
  "containsSecret": false,
  "secrets": []
}}

### Input Data
{}
"""

EXPECTED_JSON_SCHEMA = {
	"containsSecret": bool,
	"secrets": list
}

class ExpectedJsonSchema(BaseModel):
    containsSecret: bool
    secrets: List[str]

### CLASSIFICATION
PROMPT_TEMPLATE_STRINGS_XML_CLASSIFICATION = """
You are an expert in analyzing Android apps for security vulnerabilities, with a specific focus on detecting hardcoded secrets.

### Task
I will provide you with:
1. A single string extracted from an Android app's `strings.xml` file.
2. The full `strings.xml` content for context (focus on the provided string).

The string may be a potential hardcoded secret. 
A "secret" is a sensitive value that should **not be exposed publicly** because it can grant access to systems, services, or data.

### Examples of secrets:
- API keys 
- Passwords or passphrases
- Private cryptographic keys (RSA, SSH, etc.)
- OAuth tokens, session tokens, bearer tokens
- Database connection strings with credentials
- Cloud provider credentials

### Your job:
1. Determine if the string is a real hardcoded secret.
2. If it is a real secret, classify it into a **known type/service**. Try to be specific, e.g., `GOOGLE_API_KEY`, `GOOGLE_OAUTH_TOKEN`...
3. If it is clearly **not a secret** (e.g., random UUIDs, Base64 blobs), return `NOT_SECRET`.

### Hint:
Try to use the context from the full `strings.xml` to help with your decision.

### Output Format (Strict JSON)
{{
  "value": "<SECRET_STRING>",
  "type": "<SECRET_TYPE>"  // or "NOT_SECRET"
}}

### Input String
"{}"

### Full strings.xml Content
{}
"""

PROMPT_TEMPLATE_STRINGS_CODE_CLASSIFICATION = """
You are an expert in analyzing Android apps for security vulnerabilities, with a specific focus on detecting hardcoded secrets.

### Task
I will provide you with:
1. A single string found within the code of an Android app (extracted from a Jimple class).
2. The complete Jimple code of that class (for context focus on the provided string).

The string may be a potential hardcoded secret.  
A "secret" is a sensitive value that should **not be exposed publicly** because it can grant access to systems, services, or data.

### Examples of secrets:
- API keys
- Passwords or passphrases
- Private cryptographic keys (RSA, SSH, etc.)
- OAuth tokens, session tokens, bearer tokens
- Database connection strings with credentials
- Cloud provider credentials

### Your job:
1. Determine if the string is a real hardcoded secret.
2. If it is a real secret, classify it into a **known type/service**. Try to be specific, e.g., `GOOGLE_API_KEY`, `GOOGLE_OAUTH_TOKEN`...
3. If it is clearly **not a secret** (e.g., random UUIDs, Base64 blobs, generic log/debug messages), return `NOT_SECRET`.

### Hint:
Use the surrounding class code context (variable names, method calls, API usage) to refine your judgment.

### Output Format (Strict JSON)
{{
  "value": "<SECRET_STRING>",
  "type": "<SECRET_TYPE>"  // or "NOT_SECRET"
}}

### Input String
"{}"

### Full Class Code (Jimple)
{}

"""

EXPECTED_JSON_SCHEMA_CLASSIFICATION = {
	"value": str,
	"type": str
}

class ExpectedJsonSchemaClassification(BaseModel):
    value: str
    type: str

# To avoid confusion, we will use a strict RETRY_PROMPT
RETRY_PROMPT = "Please respond ONLY with a valid JSON object as specified in the prompt. No extra text or explanations are needed."