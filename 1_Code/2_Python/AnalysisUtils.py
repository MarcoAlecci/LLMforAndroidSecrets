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

# SecretLocAnalyzer Class: Main class to handle the entire processing pipeline for an app
class SecretLocAnalyzer:

	# Attributes
	resultsCodeStrings				= []
	resultsXmlStrings				= []
	resultsCodeStringsWithContext	= []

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
	
	# OLD ONE: More strings for each request (all the strings from the same class)
	# # Analyze the strings extracted from code, class by class, with context
	# def analyzeCodeStringsWithContextWithLLM(self, numClassesThreshold = 100):
	# 	# To store all results
	# 	containsSecret = False
	# 	allSecrets 	   = []
		
	# 	# Number of classes to analyze
	# 	numClasses = len(self.app.codeStringsByClass)
	# 	print("--- 🔸 Num Classes: {}".format(numClasses))

	# 	# If too many classes, skip this step and raise an exception
	# 	if numClasses > numClassesThreshold:
	# 		raise Exception("TOO_MANY_CLASSES")

	# 	# Test purposes: Limit to 5 classes
	# 	# self.app.codeStringsByClass = self.app.codeStringsByClass[:5]

	# 	# Iterate over all classes
	# 	for idx, classObj in enumerate(self.app.codeStringsByClass):
			
	# 		# Retrieve class info
	# 		className     = classObj["className"]
	# 		listOfStrings = classObj["listOfStrings"]
	# 		classContent  = classObj["classContent"]

	# 		# Create the prompt
	# 		prompt = PROMPT_TEMPLATE_STRINGS_CODE_WITH_CONTEXT.format(
	# 			"\n".join(listOfStrings),
	# 			classContent
	# 		)

	# 		# Test purposes: Print the prompt
	# 		# print("--- 🔹 LLM Prompt:\n {}".format(prompt))

	# 		# Send to LLM (If too long, skip the class)
	# 		try:
	# 			jsonResult = LLMUtils.sendPromptAndRetry(
	# 				prompt				= prompt,
	# 				llmInterface		= self.llmInterface,
	# 				retryPrompt			= RETRY_PROMPT,
	# 				expectedSchema		= EXPECTED_JSON_SCHEMA,
	# 				expectedSchemaClass = ExpectedJsonSchema
	# 		)
				

	# 		except LLMUtils.PromptTooLongException as e:
	# 			print("--- ⏩ [SKIP] Prompt too long for class: {}".format(className))
	# 			continue

	# 		# Print class info only if contains secrets
	# 		if jsonResult.get("containsSecret", True):
	# 			print("---" * 15)
	# 			print("--- 🔹 Class      : {}/{}".format(idx+1, numClasses))
	# 			print("--- 🔹 ClassName  : {}".format(className))
	# 			print("--- 🔹 N. Strings : {}".format(len(listOfStrings)))
	# 			print("--- 🔹 Code Strings Analysis Results:\n", jsonResult)

	# 			# Merge results
	# 			containsSecret = True
	# 			allSecrets.extend(jsonResult.get("secrets", []))
		
	# 		# # Old way : Results List  
	# 		# jsonResultsList.append({
	# 		# 	"className"     	: className,
	# 		# 	"classNumStrings"	: len(listOfStrings),
	# 		# 	"classResults"  	: jsonResult
	# 		# })

	# 	# Final merged result
	# 	finalResult = {
	# 		"containsSecret": containsSecret,
	# 		"secrets"		: allSecrets
	# 	}

	# 	# Store the results
	# 	self.resultsCodeStringsWithContext = finalResult["secrets"]

	# 	return finalResult

	# 	# Analyze the strings extracted from code, class by class, with context

	# NEW ONE: Only one string per request (still using class code context)
	def analyzeCodeStringsWithContextWithLLM(self, numRequestsThreshold = 100):
		# To store all results
		containsSecret = False
		allSecrets 	   = []
		
		# Number of classes to analyze
		numStrings = len(self.app.codeStrings)
		print("--- 🔸 Num Strings: {}".format(numStrings))

		# If too many requests, skip this step and raise an exception
		if numStrings > numRequestsThreshold:
			raise Exception("TOO_MANY_STRINGS")
		
		# Enumreate through all the strings
		for idx, string in enumerate(self.app.codeStrings):
			# print("--- 🔸 Code Strings [{}/{}]: {}".format(idx+1, numStrings, string))

			# Find the class object for this secret
			classObj = next((obj for obj in self.app.codeStringsWithContext if string in obj["string"]), None)

			# If class content not found, skip this string
			if classObj:
				classContent = classObj.get("classContent", "")
			else:
				print("--- ⚠️ [Warning] Class content not found for secret: {}".format(string))
				continue

			# Retrieve class info
			className     = classObj["className"]
			classContent  = classObj["classContent"]


			# Create the prompt
			prompt = PROMPT_TEMPLATE_STRINGS_CODE_WITH_CONTEXT.format(string, classContent)

			# Test purposes: Print the prompt
			#print("--- 🔹 LLM Prompt:\n {}".format(prompt))

			# Send to LLM (If too long, skip the class)
			try:
				jsonResult = LLMUtils.sendPromptAndRetry(
					prompt				= prompt,
					llmInterface		= self.llmInterface,
					retryPrompt			= RETRY_PROMPT,
					expectedSchema		= EXPECTED_JSON_SCHEMA,
					expectedSchemaClass = ExpectedJsonSchema
			)
				

			except LLMUtils.PromptTooLongException as e:
				print("--- ⏩ [SKIP] Prompt too long for class: {}".format(className))
				continue

			# Print class info only if contains secrets
			if jsonResult.get("containsSecret", True):
				print("---" * 15)
				print("--- 🔹 ClassName  : {}".format(className))
				print("--- 🔹 Code Strings Analysis Results:\n", jsonResult)

				# Merge results
				containsSecret = True
				allSecrets.extend(jsonResult.get("secrets", []))
		
			# # Old way : Results List  
			# jsonResultsList.append({
			# 	"className"     	: className,
			# 	"classNumStrings"	: len(listOfStrings),
			# 	"classResults"  	: jsonResult
			# })

		# Remove duplicates (order does not matter)
		allSecrets = list(set(allSecrets))

		# Final merged result
		finalResult = {
			"containsSecret": containsSecret,
			"secrets"		: allSecrets
		}

		# Store the results
		self.resultsCodeStringsWithContext = finalResult["secrets"]

		return finalResult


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

# Helper: Create a dictionary report for the entire app analysis, including codeStringsWithContext
def createAppAnalysisReportWithContext(
    app, 
    appProcessingPhaseReport, 
    xmlStringsPhaseReport, 
    codeStringsPhaseReport,
    codeStringsWithContextPhaseReport,
    xmlStringsClassificationPhaseReport,
    codeStringsClassificationPhaseReport
):

    # Collect statuses
    statuses = [
        appProcessingPhaseReport.get("status"),
        codeStringsPhaseReport.get("status"),
        codeStringsWithContextPhaseReport.get("status"),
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
            codeStringsWithContextPhaseReport,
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
            "overallStatus"                        : overallStatus,
            "overallElapsedTime"                   : overallElapsedTime,
            "appProcessing"                        : appProcessingPhaseReport,
            "xmlStrings"                            : xmlStringsPhaseReport,
            "codeStrings"                           : codeStringsPhaseReport,
            "codeStringsWithContext"                : codeStringsWithContextPhaseReport,
            "xmlStringsClassification"             : xmlStringsClassificationPhaseReport,
            "codeStringsClassification"            : codeStringsClassificationPhaseReport,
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
# PROMPT_TEMPLATE_STRINGS_XML = """
# You are an expert in analyzing Android Apps for security vulnerabilities, with a specific focus on detecting **real hardcoded secrets**.

# ### Task
# I am providing you with the content of a `strings.xml` file extracted from an Android APK.  
# Your job is to determine if the provided XML contains **real hardcoded secrets**.

# ### Definition of a REAL SECRET
# A "secret" is a sensitive value that should not be exposed publicly because it can grant access to systems, services, or data.

# Examples of secrets:
# - API keys (e.g., Google Maps API key, Firebase key, OpenAI key)
# - Passwords or passphrases
# - Private cryptographic keys (RSA, SSH, etc.)
# - OAuth tokens, session tokens, bearer tokens
# - Database connection strings with credentials
# - Cloud provider credentials (AWS access key, Azure secret, etc.)

# ### Do NOT return:
# - AdMob identifiers (e.g., ca-app-pub-xxxxxxxxxxxxxxxx)
# - Public certificate headers/footers (e.g., MIIBIjANBgkqhkiG…)
# - Random UUIDs
# - Base64 blobs unless they clearly represent credentials
# - File paths, log messages, harmless constants

# ### Rules
# 1. Return **only the secret values**, not variable names or identifiers.  
#    Example: If XML has `<string name="google_api_key">AIzaSy...</string>`, return only `"AIzaSy..."`.
# 2. If no valid secret is found, return `containsSecret = false`.
# 3. Avoid false positives by strictly following the above definition.
# 4. If the secret is part of a larger string, return only the relevant part in the field value. (e.g. remove key=... or Bearer)

# ### Output Format (Strict JSON)
# If a secret is detected:
# {{
#   "containsSecret": true,
#   "secrets": ["<SECRET_STRING_1>", "<SECRET_STRING_2>", ...]
# }}

# If no secret is detected:
# {{
#   "containsSecret": false,
#   "secrets": []
# }}

# ### Input Data
# {}
# """

PROMPT_TEMPLATE_STRINGS_XML = """
You are an expert analyzer that inspects an Android `strings.xml` file and MUST determine whether it contains REAL hardcoded secrets. Follow these rules exactly.

Definitions & scope
1. A REAL SECRET is any value that can be used to access or manipulate data/resources, cause financial cost via APIs, or enable DoS by exhausting invocation limits. Examples: API keys, private keys, passwords, OAuth tokens, bearer/session tokens, DB connection strings with credentials, cloud provider credentials (AWS/Azure/GCP), and service account keys.
2. Do NOT treat the following as secrets: AdMob identifiers (e.g., ca-app-pub-xxxxxxxxxxxxxxxx), public certificate headers/footers (e.g., "-----BEGIN CERTIFICATE-----" blocks), standalone random UUIDs, harmless constants, general file paths, log messages, or Firebase project identifiers / project-hosted URLs (examples to ignore: any host matching `*.firebaseio.com`, `*.firebasedatabase.app`, `*.appspot.com`, `GOOGLE_PROJECT_ID`-style values). Do not flag Firebase URLs or Google project IDs as secrets.
3. Avoid false positives — do not flag random strings unless they clearly represent or are used as credentials (password-like context, known key formats, embedded tokens).

Processing steps (mandatory)
1. Parse the XML and extract every `<string>` value. For each extracted value:
   a. Trim whitespace and remove surrounding wrappers like `key=`, `token=`, `Bearer `, `bearer `, or `password=` before analysis. If a secret is inside a larger value, return only the secret substring.
   b. Test common secret patterns (but not limited to): Google API keys (`AIza`...), Firebase server keys, OAuth `ya29.` tokens, AWS Access Key IDs (`AKIA`...), AWS secret keys, Azure keys, service account JSON, private key markers (`-----BEGIN PRIVATE KEY-----`), JWT-looking tokens (three dot-separated base64url parts), database URIs with `user:pass@host`, and long high-entropy strings used in headers or config.
   c. If the value is a Base64 string (detect using padding and charset), attempt to decode it. If decoding succeeds and the decoded payload matches any secret pattern (JSON containing keys/secrets, `-----BEGIN PRIVATE KEY-----`, `password=`, `api_key`, bearer tokens, connection strings, or high-entropy tokens), treat the decoded content as the secret and return the decoded secret (not the original base64). If decoding yields meaningless binary or unrelated data, do NOT flag it solely for being base64.
   d. If the value is a URL, check if it includes embedded credentials (e.g., `https://user:pass@host/`); if so return only the credential part (`user:pass`). Otherwise treat ordinary URLs as non-secrets. Explicitly ignore Firebase-hosted URLs and GCP project IDs as non-secrets.
2. For any keys embedded in JSON or multi-line values, extract and return only the secret string.
3. If there are multiple secrets, include them all, each as a string in the output array.

Output format (strict JSON only)
- If you detect at least one valid secret, return exactly:
{{
  "containsSecret": true,
  "secrets": ["<SECRET_STRING_1>", "<SECRET_STRING_2>", ...]
}}
- If no valid secret is found, return exactly:
{{
  "containsSecret": false,
  "secrets": []
}}

Important constraints
- Return only **secret values** (no variable names, no XML tags, no file paths).
- If a secret is wrapped (e.g. `key=ABCDEF` or `Bearer ABCDEF`), return only `ABCDEF`.
- Do not label or explain—only output the strict JSON above and nothing else.
- Use conservative heuristics to avoid false positives. When in doubt, prefer NOT to flag.

### Input Data
{}
"""

# PROMPT_TEMPLATE_STRINGS_CODE = """
# You are an expert in analyzing Android Apps for security vulnerabilities, with a specific focus on detecting **real hardcoded secrets**.

# ### Task
# I am providing you with a list of strings extracted from all the code of an Android APK.  
# Your job is to determine if the provided list contains **real hardcoded secrets**.

# ### Definition of a REAL SECRET
# A "secret" is a sensitive value that should not be exposed publicly because it can grant access to systems, services, or data.

# Examples of secrets:
# - API keys (e.g., Google Maps API key, Firebase key, OpenAI key)
# - Passwords or passphrases
# - Private cryptographic keys (RSA, SSH, etc.)
# - OAuth tokens, session tokens, bearer tokens
# - Database connection strings with credentials
# - Cloud provider credentials (AWS access key, Azure secret, etc.)

# ### Do NOT return:
# - AdMob identifiers (e.g., ca-app-pub-xxxxxxxxxxxxxxxx)
# - Public certificate headers/footers (e.g., MIIBIjANBgkqhkiG…)
# - Random UUIDs
# - Base64 blobs unless they clearly represent credentials
# - File paths, log messages, harmless constants

# ### Rules
# 1. Return **only the secret values**, not variable names or identifiers.  
#    Example: If a string pair is `"google_api_key", "AIza..."`, return only `"AIza..."`.
# 2. If no valid secret is found, return `containsSecret = false`.
# 3. Avoid false positives by strictly following the above definition.
# 4. If the secret is part of a larger string, return only the relevant part in the field value. (e.g. remove key=... or Bearer)

# ### Output Format (Strict JSON)
# If a secret is detected:
# {{
#   "containsSecret": true,
#   "secrets": ["<SECRET_STRING_1>", "<SECRET_STRING_2>", ...]
# }}

# If no secret is detected:
# {{
#   "containsSecret": false,
#   "secrets": []
# }}

# ### Input Data
# {}
# """

PROMPT_TEMPLATE_STRINGS_CODE = """
You are an expert in analyzing Android Apps for security vulnerabilities, with a specific focus on detecting **potential hardcoded secrets**.

### Task
I am providing you with a list of strings extracted from all the code of an Android APK.  
Your job is to determine if the provided list contains **potential hardcoded secrets**, even if contextual evidence is limited.

### Definition of a POTENTIAL SECRET
A "potential secret" is any string that *appears* to be a credential, token, key, or password that could be used to access systems, data, APIs, or incur unintended costs — even if context is unknown.

### Detect and flag as potential secrets:
- API keys or access tokens (e.g., Google Maps API key, Firebase key, OpenAI key, Stripe key, etc.)
- Passwords, passphrases, or secret phrases
- Private cryptographic keys (RSA, SSH, EC, etc.)
- OAuth, bearer, session, or refresh tokens
- Database credentials or connection strings containing username/password
- Cloud provider credentials (AWS, Azure, GCP, etc.)
- Service account or JWT-like tokens
- Any long high-entropy string that matches known credential patterns or formats

### Do NOT flag as potential secrets:
- AdMob identifiers (e.g., `ca-app-pub-xxxxxxxxxxxxxxxx`)
- Firebase URLs or Google project IDs (e.g., `*.firebaseio.com`, `*.firebasedatabase.app`, `*.appspot.com`, `GOOGLE_PROJECT_ID`)
- Public certificate or key headers/footers (e.g., `-----BEGIN CERTIFICATE-----`, `MIIBIjANBgkqhkiG9w0...`)
- Random UUIDs (e.g., `550e8400-e29b-41d4-a716-446655440000`)
- File paths, log messages, timestamps, or harmless constants
- Random base64 strings unless, when decoded, the payload clearly contains secrets (such as `api_key`, `password`, or private key markers)

### Special handling rules:
1. If a string is **base64-encoded**, decode it and analyze the decoded output:
   - If the decoded content contains structured secrets (e.g., JSON with `apiKey`, `password`, `token`, or a private key), return the decoded secret(s).
   - If decoding produces random or meaningless data, ignore it.
2. If the string **contains key/value patterns**, extract only the sensitive value.  
   Examples:
   - From `"api_key=AIzaSyABC123"` → return `"AIzaSyABC123"`.
   - From `"Bearer ya29.a0AfH6SM..."` → return `"ya29.a0AfH6SM..."`.
3. If a string looks like a URL, only flag it if it includes embedded credentials (`user:password@host`), not ordinary endpoints.
4. Prioritize accuracy — when uncertain, prefer NOT to flag.

### Output Format (Strict JSON)
If one or more potential secrets are found:
{{
  "containsSecret": true,
  "secrets": ["<SECRET_STRING_1>", "<SECRET_STRING_2>", ...]
}}

If no potential secrets are found:
{{
  "containsSecret": false,
  "secrets": []
}}

### Output Constraints
- Return **only** secret values — no variable names, labels, or additional text.
- Do not include explanations or commentary — only the strict JSON.
- Be conservative to minimize false positives.

### Input Data
{}
"""

# PROMPT_TEMPLATE_STRINGS_CODE_WITH_CONTEXT = """
# You are an expert in analyzing Android Apps for security vulnerabilities, with a specific focus on detecting **real hardcoded secrets**.

# ### Task
# I am providing you with:
# 1. A list of strings extracted from a specific class inside an Android APK.
# 2. The complete code of that class (in Jimple).

# Your job is to analyze the provided strings **in the context of the class code** to determine whether they contain **real hardcoded secrets**.

# ### Definition of a REAL SECRET
# A "secret" is a sensitive value that should not be exposed publicly because it can grant access to systems, services, or data.

# Examples of secrets:
# - API keys (e.g., Google Maps API key, Firebase key, OpenAI key)
# - Passwords or passphrases
# - Private cryptographic keys (RSA, SSH, etc.)
# - OAuth tokens, session tokens, bearer tokens
# - Database connection strings with credentials
# - Cloud provider credentials (AWS access key, Azure secret, etc.)

# ### Do NOT return:
# - AdMob identifiers (e.g., ca-app-pub-xxxxxxxxxxxxxxxx)
# - Public certificate headers/footers (e.g., MIIBIjANBgkqhkiG…)
# - Random UUIDs
# - Base64 blobs unless they clearly represent credentials
# - File paths, log messages, harmless constants

# ### Rules
# 1. Use the **class code context** to confirm whether a suspicious string is actually used as a credential or constant.  
# 2. Return **only the secret values**, not variable names or identifiers.  
#    Example: If code has `"google_api_key", "AIza..."`, return only `"AIza..."`.
# 3. If no valid secret is found, return `containsSecret = false`.
# 4. Avoid false positives by strictly following the above definition.
# 5. If the secret is part of a larger string, return only the relevant part in the field value. (e.g. remove key=... or Bearer)

# ### Output Format (Strict JSON)
# If a secret is detected:
# {{
#   "containsSecret": true,
#   "secrets": ["<SECRET_STRING_1>", "<SECRET_STRING_2>", ...]
# }}

# If no secret is detected:
# {{
#   "containsSecret": false,
#   "secrets": []
# }}

# ### Input Data
# STRINGS EXTRACTED FROM THE CLASS:
# {}

# FULL CLASS CODE (Jimple):
# {}
# """

# OLD ONE: More strings for each request (all the strings from the same class)
# PROMPT_TEMPLATE_STRINGS_CODE_WITH_CONTEXT = """
# You are an expert in analyzing Android Apps for security vulnerabilities, with a specific focus on detecting **potential hardcoded secrets**.

# ### Task
# I am providing you with:
# 1. A list of strings extracted from a specific class inside an Android APK.
# 2. The complete code of that class (in Jimple).

# Your job is to determine if the provided list contains **potential hardcoded secrets**, using the **class code context** to guide your analysis.

# ### Definition of a POTENTIAL SECRET
# A "potential secret" is any string that *appears* to be a credential, token, key, or password that could be used to access systems, data, APIs, or incur unintended costs — even if context is unknown.

# ### Detect and flag as potential secrets:
# - API keys or access tokens (e.g., Google Maps API key, Firebase key, OpenAI key, Stripe key, etc.)
# - Passwords, passphrases, or secret phrases
# - Private cryptographic keys (RSA, SSH, EC, etc.)
# - OAuth, bearer, session, or refresh tokens
# - Database credentials or connection strings containing username/password
# - Cloud provider credentials (AWS, Azure, GCP, etc.)
# - Service account or JWT-like tokens
# - Any long high-entropy string that matches known credential patterns or formats

# ### Do NOT flag as potential secrets:
# - AdMob identifiers (e.g., `ca-app-pub-xxxxxxxxxxxxxxxx`)
# - Firebase URLs or Google project IDs (e.g., `*.firebaseio.com`, `*.firebasedatabase.app`, `*.appspot.com`, `GOOGLE_PROJECT_ID`)
# - Public certificate or key headers/footers (e.g., `-----BEGIN CERTIFICATE-----`, `MIIBIjANBgkqhkiG9w0...`)
# - Random UUIDs (e.g., `550e8400-e29b-41d4-a716-446655440000`)
# - File paths, log messages, timestamps, or harmless constants
# - Random base64 strings unless, when decoded, the payload clearly contains secrets (such as `api_key`, `password`, or private key markers)

# ### Special handling rules:
# 1. If a string is **base64-encoded**, decode it and analyze the decoded output:
#    - If the decoded content contains structured secrets (e.g., JSON with `apiKey`, `password`, `token`, or a private key), return the decoded secret(s).
#    - If decoding produces random or meaningless data, ignore it.
# 2. If the string **contains key/value patterns**, extract only the sensitive value.  
#    Examples:
#    - From `"api_key=AIzaSyABC123"` → return `"AIzaSyABC123"`.
#    - From `"Bearer ya29.a0AfH6SM..."` → return `"ya29.a0AfH6SM..."`.
# 3. If a string looks like a URL, only flag it if it includes embedded credentials (`user:password@host`), not ordinary endpoints.
# 4. Use the **class code context** to confirm whether a suspicious string is actually used as a credential or constant.
# 5. Prioritize accuracy — when uncertain, prefer NOT to flag.

# ### Output Format (Strict JSON)
# If one or more potential secrets are found:
# {{
#   "containsSecret": true,
#   "secrets": ["<SECRET_STRING_1>", "<SECRET_STRING_2>", ...]
# }}

# If no potential secrets are found:
# {{
#   "containsSecret": false,
#   "secrets": []
# }}

# ### Output Constraints
# - Return **only** secret values — no variable names, labels, or additional text.
# - Do not include explanations or commentary — only the strict JSON.
# - Be conservative to minimize false positives.

# ### Input Data
# STRINGS EXTRACTED FROM THE CLASS:
# {}

# FULL CLASS CODE (Jimple):
# {}
# """

# NEW ONE: Only one string per request (still using class code context)
PROMPT_TEMPLATE_STRINGS_CODE_WITH_CONTEXT = """
You are an expert in analyzing Android Apps for security vulnerabilities, with a specific focus on detecting **potential hardcoded secrets**.

### Task
I am providing you with:
1. A single string extracted from a specific class inside an Android APK.
2. The complete code of that class (in Jimple).

Your job is to determine if the provided string is a **potential hardcoded secret**, using the **class code context** to guide your analysis.

### Definition of a POTENTIAL SECRET
A "potential secret" is any string that *appears* to be a credential, token, key, or password that could be used to access systems, data, APIs, or incur unintended costs — even if context is unknown.

### Detect and flag as potential secrets:
- API keys or access tokens (e.g., Google Maps API key, Firebase key, OpenAI key, Stripe key, etc.)
- Passwords, passphrases, or secret phrases
- Private cryptographic keys (RSA, SSH, EC, etc.)
- OAuth, bearer, session, or refresh tokens
- Database credentials or connection strings containing username/password
- Cloud provider credentials (AWS, Azure, GCP, etc.)
- Service account or JWT-like tokens
- Any long high-entropy string that matches known credential patterns or formats

### Do NOT flag as potential secrets:
- AdMob identifiers (e.g., `ca-app-pub-xxxxxxxxxxxxxxxx`)
- Firebase URLs or Google project IDs (e.g., `*.firebaseio.com`, `*.firebasedatabase.app`, `*.appspot.com`, `GOOGLE_PROJECT_ID`)
- Public certificate or key headers/footers (e.g., `-----BEGIN CERTIFICATE-----`, `MIIBIjANBgkqhkiG9w0...`)
- Random UUIDs (e.g., `550e8400-e29b-41d4-a716-446655440000`)
- File paths, log messages, timestamps, or harmless constants
- Random base64 strings unless, when decoded, the payload clearly contains secrets (such as `api_key`, `password`, or private key markers)

### Special handling rules:
1. If the string is **base64-encoded**, decode it and analyze the decoded output:
   - If the decoded content contains structured secrets (e.g., JSON with `apiKey`, `password`, `token`, or a private key), return the decoded secret(s).
   - If decoding produces random or meaningless data, ignore it.
2. If the string **contains key/value patterns**, extract only the sensitive value.  
   Examples:
   - From `"api_key=AIzaSyABC123"` → return `"AIzaSyABC123"`.
   - From `"Bearer ya29.a0AfH6SM..."` → return `"ya29.a0AfH6SM..."`.
3. If the string looks like a URL, only flag it if it includes embedded credentials (`user:password@host`), not ordinary endpoints.
4. Use the **class code context** to confirm whether a suspicious string is actually used as a credential or constant.
5. Prioritize accuracy — when uncertain, prefer NOT to flag.

### Output Format (Strict JSON)
If the string is a potential secret:
{{
  "containsSecret": true,
  "secrets": ["<SECRET_STRING>"]
}}

If it is not a potential secret:
{{
  "containsSecret": false,
  "secrets": []
}}

### Output Constraints
- Return **only** secret values — no variable names, labels, or additional text.
- Do not include explanations or commentary — only the strict JSON.
- Be conservative to minimize false positives.

### Input Data
STRING EXTRACTED FROM THE CLASS:
{}

FULL CLASS CODE (Jimple):
{}
"""


EXPECTED_JSON_SCHEMA = {
	"containsSecret": bool,
	"secrets": list
}

class ExpectedJsonSchema(BaseModel):
    containsSecret: bool
    secrets: List[str]

# # Classifications Prompts
# PROMPT_TEMPLATE_STRINGS_XML_CLASSIFICATION = """
# You are an expert in analyzing Android apps for security vulnerabilities, with a specific focus on detecting hardcoded secrets.

# ### Task
# I will provide you with:
# 1. A single string extracted from an Android app's `strings.xml` file.
# 2. The full `strings.xml` content for context (focus on the provided string).

# The string may be a potential hardcoded secret. 
# A "secret" is a sensitive value that should **not be exposed publicly** because it can grant access to systems, services, or data.

# ### Examples of secrets:
# - API keys (e.g., Google Maps API key, Firebase key, OpenAI key)
# - Passwords or passphrases
# - Private cryptographic keys (RSA, SSH, etc.)
# - OAuth tokens, session tokens, bearer tokens
# - Database connection strings with credentials
# - Cloud provider credentials (AWS access key, Azure secret, etc.)

# ### Your job:
# 1. Determine if the string is a real hardcoded secret.
# 2. If it is a real secret, classify it into a **known type/service**. Try to be specific, e.g., `GOOGLE_API_KEY`, `GOOGLE_OAUTH_TOKEN`...
# 3. If it is clearly **not a secret** (e.g., random UUIDs, Base64 blobs), return `NOT_SECRET`.
# 4. If you are unsure but it looks like a secret, return `UNNKOWN`.

# ### Hint:
# Try to use the context from the full `strings.xml` to help with your decision.

# ### Output Format (Strict JSON)
# {{
#   "value": "<SECRET_STRING>",
#   "type": "<SECRET_TYPE>"  // or "NOT_SECRET" or "UNKNOWN"
# }}

# ### Input String
# "{}"

# ### Full strings.xml Content
# {}
# """

PROMPT_TEMPLATE_STRINGS_XML_CLASSIFICATION = """
You are an expert in analyzing Android apps for security vulnerabilities, with a specific focus on detecting **hardcoded secrets** in Android resources.

### Task
I will provide you with:
1. A single string extracted from an Android app's `strings.xml` file.
2. The full `strings.xml` content for context (focus primarily on the provided string).

The string may be a **potential hardcoded secret**.

### Definition
A **hardcoded secret** is any value that, if exposed, could allow unauthorized access to systems, APIs, services, or data, or incur financial cost through unintended API usage.

### Known examples of real secrets
- API keys (e.g., Google Maps API, Firebase server key, OpenAI key)
- Passwords or passphrases
- Private cryptographic keys (RSA, SSH, EC, etc.)
- OAuth tokens, bearer tokens, session tokens, refresh tokens
- Database connection strings with embedded credentials
- Cloud provider credentials (AWS, Azure, GCP, etc.)
- Service account JSON keys or JWT tokens

### Explicitly NOT secrets
Do **not** classify the following as secrets:
- AdMob identifiers (e.g., `ca-app-pub-xxxxxxxxxxxxxxxx`)
- Firebase or GCP project identifiers and endpoints (`*.firebaseio.com`, `*.firebasedatabase.app`, `*.appspot.com`, `GOOGLE_PROJECT_ID`)
- Public certificate headers/footers or signatures (e.g., `-----BEGIN CERTIFICATE-----`, `MIIBIjANBgkqhkiG9w0...`)
- Random UUIDs (e.g., `550e8400-e29b-41d4-a716-446655440000`)
- Harmless constants, log tags, feature names, version strings, color codes, file paths, or localized UI text
- Base64 or hex strings unless the decoded content clearly contains secrets (e.g., keys, passwords, tokens)

### Classification rules
1. If the string matches a **known key pattern or token format**, classify it precisely, e.g.:
   - `"AIza..."` → `GOOGLE_API_KEY`
   - `"AKIA..."` → `AWS_ACCESS_KEY`
   - `"-----BEGIN PRIVATE KEY-----"` → `PRIVATE_KEY`
   - `"sk-live..."` → `STRIPE_SECRET_KEY`
2. If decoding base64 reveals a clear secret (contains keys, `apiKey`, `password`, tokens, or PEM blocks), classify according to its decoded content.
3. If the value appears high-entropy, structured like a credential, but lacks clear identification, classify as `"UNKNOWN"`.
4. If the value clearly does **not** pose any security risk (e.g., human-readable text, non-sensitive config, URLs without credentials, or identifiers excluded above), classify as `"NOT_SECRET"`.
5. Use the **context from the full `strings.xml`** (string name, nearby entries, or section grouping) to refine your decision.

### Output Format (strict JSON only)
{{
  "value": "<STRING_VALUE>",
  "type": "<SECRET_TYPE>"  // or "NOT_SECRET" or "UNKNOWN"
}}

### Input String
"{}"

### Full strings.xml Content
{}
"""

# PROMPT_TEMPLATE_STRINGS_CODE_CLASSIFICATION = """
# You are an expert in analyzing Android apps for security vulnerabilities, with a specific focus on detecting hardcoded secrets.

# ### Task
# I will provide you with:
# 1. A single string found within the code of an Android app (extracted from a Jimple class).
# 2. The complete Jimple code of that class (for context — focus on the provided string).

# The string may be a potential hardcoded secret.  
# A "secret" is a sensitive value that should **not be exposed publicly** because it can grant access to systems, services, or data.

# ### Examples of secrets:
# - API keys (e.g., Google Maps API key, Firebase key, OpenAI key)
# - Passwords or passphrases
# - Private cryptographic keys (RSA, SSH, etc.)
# - OAuth tokens, session tokens, bearer tokens
# - Database connection strings with credentials
# - Cloud provider credentials (AWS access key, Azure secret, etc.)

# ### Your job:
# 1. Determine if the string is a real hardcoded secret.
# 2. If it is a real secret, classify it into a **known type/service**. Try to be specific, e.g., `GOOGLE_API_KEY`, `GOOGLE_OAUTH_TOKEN`...
# 3. If it is clearly **not a secret** (e.g., random UUIDs, Base64 blobs, generic log/debug messages), return `NOT_SECRET`.
# 4. If you are unsure but it looks like a secret, return `UNKNOWN`.

# ### Hint:
# Use the surrounding class code context (variable names, method calls, API usage) to refine your judgment.

# ### Output Format (Strict JSON)
# {{
#   "value": "<SECRET_STRING>",
#   "type": "<SECRET_TYPE>"  // or "NOT_SECRET" or "UNKNOWN"
# }}

# ### Input String
# "{}"

# ### Full Class Code (Jimple)
# {}

# """

PROMPT_TEMPLATE_STRINGS_CODE_CLASSIFICATION = """
You are an expert in analyzing Android apps for security vulnerabilities, with a specific focus on identifying **real hardcoded secrets** in code.

### Task
You will receive:
1. A single string extracted from the app's compiled code (in Jimple format).
2. The full Jimple class code for context.

This string may be a **potential hardcoded secret** discovered in a previous scan.  
Your job is to confirm whether it is a **real secret**, classify it, or dismiss it as **not a secret** using contextual evidence.

---

### Definition of a Real Hardcoded Secret
A **real secret** is a sensitive value that can:
- Grant access to systems, APIs, or data,
- Allow impersonation or privilege escalation,
- Cause financial costs (API usage, cloud calls),
- Or otherwise expose private resources or credentials.

---

### Examples of real secrets
- API keys (Google Maps, Firebase, OpenAI, Stripe, etc.)
- Passwords or passphrases
- Private cryptographic keys (RSA, EC, SSH, etc.)
- OAuth, bearer, refresh, or session tokens
- Database connection strings or credentials (with user/pass)
- Cloud provider credentials (AWS, Azure, GCP)
- Service account JSON keys, JWTs, or signed tokens

---

### Explicitly NOT secrets
Do **not** classify the following as secrets:
- **Variable names, constant names, or identifiers**  
  Examples: `USER_SESSION_ID`, `API_KEY`, `PASSWORD`, `AUTH_TOKEN`, `ACCESS_KEY`, `SECRET_KEY` — these are symbolic names, not values.
- AdMob IDs (e.g., `ca-app-pub-xxxxxxxxxxxxxxxx`)
- Firebase/GCP project IDs or URLs (`*.firebaseio.com`, `*.appspot.com`, `GOOGLE_PROJECT_ID`)
- Public certificate headers, PEM blocks, or signature blobs
- Random UUIDs (e.g., `550e8400-e29b-41d4-a716-446655440000`)
- Harmless constants: version strings, error messages, debug/log tags, feature flags, app names, user-agent strings
- File paths, JSON keys, XML tags, resource identifiers
- Base64 or hex-encoded strings that decode to meaningless or non-sensitive data
- Strings used clearly in UI text, analytics, or logging

---

### Classification Rules

1. **Leverage Code Context (Jimple):**
   - Inspect how and where the string is used.
   - Check variable names, assignments, method calls, and API invocations.
   - Secret indicators:
     - Assigned to variables like `apiKey`, `token`, `password`, `authHeader`, etc.
     - Passed into authentication, networking, or encryption APIs.
   - Non-secret indicators:
     - Used only as an identifier name, debug tag, log label, or key in a map.
     - Appears in `print`, `Log.d`, or error messages.
     - Used as class/field name, annotation, or configuration label.

2. **If a real secret is confirmed**, classify it precisely:
   - `"AIza..."` → `GOOGLE_API_KEY`
   - `"ya29."` → `GOOGLE_OAUTH_TOKEN`
   - `"AKIA..."` → `AWS_ACCESS_KEY`
   - `"-----BEGIN PRIVATE KEY-----"` → `PRIVATE_KEY`
   - `"sk-live..."` → `STRIPE_SECRET_KEY`
   - JWT-like pattern (`xxx.yyy.zzz`) → `JWT_TOKEN`

3. **If the value is encoded (Base64, hex, etc.):**
   - Decode and inspect the content.
   - If decoding reveals sensitive content (e.g., key, token, PEM), classify based on type.
   - If it decodes to text that looks like an identifier or variable name, classify as `NOT_SECRET`.

4. **Uncertainty rule:**
   - If the string *looks* like a secret (e.g., high-entropy or credential format) but cannot be confirmed by context → label `"UNKNOWN"`.
   - If it’s clearly just a variable name, label `"NOT_SECRET"`.

---

### Output Format (strict JSON only)
{{
  "value": "<STRING_VALUE>",
  "type": "<SECRET_TYPE>"  // or "NOT_SECRET" or "UNKNOWN"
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

# To avoid confusion, we will use a strict retry prompt
RETRY_PROMPT = "Please respond ONLY with a valid JSON object as specified in the prompt. No extra text or explanations are needed."