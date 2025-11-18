from   collections  import defaultdict
from   dotenv       import load_dotenv
from   pathlib      import Path
import subprocess
import requests
import shutil
import time
import json
import os
import re

# App Class
class App:

	# Fields
	sha256            = None
	pkgName           = None
	apkPath           = None
	alreadyDownloaded = False

	# To store the strings
	codeStrings 			= None
	xmlStringsFile  		= None
	
	# To store the strings with context (className + classContent)
	codeStringsWithContext 	= None
	codeStringsByClass 		= None

	# Initialize the App object.
	def __init__(self, sha256, pkgName, tmpPath, downloadedApkPath = None):
		self.sha256  = sha256
		self.pkgName = pkgName
		self.apkPath = tmpPath + sha256 + ".apk"
		
		# If the app is already Downloaded somewhere:
		if downloadedApkPath is not None:
			#print("--- 📤 APK file already downloaded.")
			shutil.copy(downloadedApkPath, self.apkPath)
			self.alreadyDownloaded = True
				
	# Download APK File from AndroZoo.
	def downloadAPK(self):

		print("\n--- ⭕ Downloading from AZ.")

		MAX_RETRIES = 10
		RETRY_DELAY = 30
		
		# Load AndroZoo API KEY
		load_dotenv()
		apiKey = os.getenv("ANDROZOO_API_KEY")
		sha256 = self.sha256
		
		# Check if the file already exists
		if os.path.exists(self.apkPath):
			print("--- 📤 APK file with SHA256 already exists.")
			print("--- ✔️ [Success] APK file already downloaded.")
			return

		# Define request parameters and headers
		params  = {"apikey": apiKey, "sha256": sha256}
		headers = {"User-Agent": "Wget/1.21.1 (linux-gnu)"}
		
		retries = 0
		while retries < MAX_RETRIES:
			print("--- 🔄 Attempt N: {}".format(retries + 1))
			
			# Make the GET request to download the APK
			response = requests.get("http://androzoo.uni.lu/api/download", params=params, headers=headers, timeout=10)

			# Check for HTTP errors
			if response.status_code in [502, 503]:
				print("--- ❌ Error: Received status code {}. Retrying in {} seconds...".format(response.status_code, RETRY_DELAY))
				retries += 1
				time.sleep(RETRY_DELAY)
			elif response.status_code == 200:
				# Save the downloaded content to the specified file path
				with open(self.apkPath, "wb") as apkFile:
					apkFile.write(response.content)

				# Store the apkPath
				self.alreadyDownloaded = True
				print("--- ✔️ [Success] APK file downloaded and saved to {}".format(self.apkPath))
				return
			else:
				print("--- ❌ Error: Received unexpected status code {}.".format(response.status_code))
				return
		
		print("--- ⚠️ [Error]: Failed to download APK after {} attempts.".format(MAX_RETRIES))

	# Delete the APK file.
	def deleteAPK(self):
		try:
			print("--- 🗑️ Deleting APK File...")
			os.remove(self.apkPath)
		except OSError as e:
			print("--- ⚠️ [Error] : {}\n".format(e))

	# Delete everything related to the analyzed app.
	def deleteAll(self):
		try:
			print("--- 🗑️ Deleting Folders and Files...")

			# Delete the APK folder from ApkTool 
			shutil.rmtree(self.apkPath[:-4])

			# Delete the strings files
			baseName = os.path.join(os.path.dirname(self.apkPath), self.apkPath[:-4])
			txtFile  = self.apkPath[:-4] + "_strings.txt"
			jsonFile = self.apkPath[:-4] + "_strings.json"

			for filePath in [txtFile, jsonFile]:
				if os.path.exists(filePath):
					os.remove(filePath)
					print("--- 🗑️ Deleted {}".format(filePath))
				else:
					print("--- ⚠️ File not found: {}".format(filePath))

		except OSError as e:
			print("--- ⚠️ Error: {}".format(e))
			
	# Decompile the APK File using ApkTool.
	def decompileWithApktool(self):
		try:
			# Command to decompile APK using Apktool
			print("\n--- ⭕ Decompiling with ApkTool.")

			# Decompile the APK file using Apktool
			command = ["apktool", "d", "-f", '-o', self.apkPath[:-4], "-q", self.apkPath]

			# Run Apktool
			subprocess.run(command, check=True)
			print("--- ✔️ [Success]")

		except subprocess.CalledProcessError as e:
			print("--- ⚠️ [Error] ApkTool failed")
			raise

	# Extract Strings usin Soot (through a JAR file)
	def extractStringsFromCode(self):
		print("\n--- ⭕ Extracting strings from code [Java]...")

		try:
			# Define JSON and TXT file paths based on APK name, in the same folder as the APK
			baseDir = os.path.dirname(self.apkPath)
			baseName = os.path.basename(self.apkPath)
			if baseName.endswith(".apk"):
				baseName = baseName[:-4]
			txtFileName  = os.path.join(baseDir, "{}_strings.txt".format(baseName))
			jsonFileName = os.path.join(baseDir, "{}_strings.json".format(baseName))

			# Define the path to the JAR file and the Android SDK path
			androidPath = os.getenv("ANDROID_PATH")
			jarPath     = (Path.cwd() / ".." / "1_Java" / "apkanalyzer" / "target" / "apkanalyzer-1.0-jar-with-dependencies.jar").resolve()

			# Command to run the JAR file with the specified parameters
			# command = ["java", "-jar", jarPath, "-a", self.apkPath, "-p", androidPath]
			command = ["java", "-Xmx16G", "-jar", jarPath, "-a", self.apkPath, "-p", androidPath]
		
			# Run the command and capture the output
			startTime = time.time()
			result    = subprocess.run(command, capture_output=True, text=True)
			endTime   = time.time()
			if result.returncode == 0:
				print("--- 🔨 Done --> Extraction Time     : {:.2f} seconds".format(endTime - startTime))
			else:
				print("--- ⚠️ [Java Error]: {}".format(result.stderr))
				raise Exception("STRING_EXTRACTION_FAILED_JAVA")
			
			# Load TXT file into codeStrings
			if os.path.exists(txtFileName):
				with open(txtFileName, "r", encoding="utf-8") as f:
					self.codeStrings = [line.strip() for line in f if line.strip()]
				print("--- 🔨 Unique Strings        [TXT]  : {}".format(len(self.codeStrings)))
			else:
				print("--- ⚠️ TXT file not found: {}".format(txtFileName))
				self.codeStrings = []

			# Load JSON file into codeStringsWithContext
			if os.path.exists(jsonFileName):
				with open(jsonFileName, "r", encoding="utf-8") as f:
					self.codeStringsWithContext = json.load(f)
				print("--- 🔨 Strings with context  [JSON] : {}".format(len(self.codeStringsWithContext)))
			else:
				print("--- ⚠️ JSON file not found: {}".format(jsonFileName))
				self.codeStringsWithContext = []

		except Exception as e:
			print("--- ⚠️ [Error with Java Extractor]  : {}".format(e))
			raise

	# Get only the 'strings.xml' file from the main 'values' folder and save its content
	def extractStringsFromXML(self):
		print("\n--- ⭕ Extracting strings from XML...")

		# Try to get the strings.xml file
		dataPath       = self.apkPath[:-4]
		valuesDir      = os.path.join(dataPath, "res", "values")
		stringsXmlPath = os.path.join(valuesDir, "strings.xml")

		# Read it
		if os.path.isfile(stringsXmlPath):
			with open(stringsXmlPath, 'r', encoding='utf-8', errors='ignore') as file:
				self.xmlStringsFile = file.read()

			# Count the number of <string ...> occurrences
			numXmlStrings = len(re.findall(r'<string[\s>]', self.xmlStringsFile))
			print("--- 🔨 Unique Strings        [XML]  : {}".format(numXmlStrings))

		else:
			print("--- ⚠️ [Error] 'strings.xml' file not found.")

	# Group extracted code strings by className + classContent
	def groupCodeStringsByClass(self):
		print("\n--- ⭕ Grouping strings by class...")

		# Check if we have any strings with context
		if not self.codeStringsWithContext:
			print("--- ⚠️ [Error] No codeStringsWithContext found.")
			return

		# Use defaultdict to neatly group by className
		groupedData = defaultdict(lambda: {"listOfStrings": [], "classContent": None})

		for item in self.codeStringsWithContext:
			className    = item["className"]
			classContent = item["classContent"]

			# Append the string to this class
			groupedData[className]["listOfStrings"].append(item["string"])

			# Store class content (should be same for all items of this class)
			groupedData[className]["classContent"] = classContent

		# Convert groupedData into a list of dicts
		codeStringsByClass = [
			{
				"className"    : className,
				"listOfStrings": data["listOfStrings"],
				"classContent" : data["classContent"]
			}
			for className, data in groupedData.items()
		]

		# Print Stats
		avgNumStrings = sum(len(c["listOfStrings"]) for c in codeStringsByClass) / len(codeStringsByClass)
		print("--- 🔨 N. Classes with strings  : {}".format(len(codeStringsByClass)))
		print("--- 🔨 Avg N. Strings per class : {:.2f}".format(avgNumStrings))

		# Store the result in the App object
		self.codeStringsByClass = codeStringsByClass

	# Filter classes so that only those starting with the package name remain
	def filterClassesWithPkgName(self):
		print("\n--- ⭕ Filtering classes(and strings) with package name...")

		# Ensure we have grouped strings first
		if not self.codeStringsByClass:
			print("--- ⚠️ [Error] No codeStringsByClass to filter.")
			return

		# Separate classes into kept and removed
		keptClasses = [
			c for c in self.codeStringsByClass
			if c["className"].startswith(self.pkgName)
		]
		removedClasses = [
			c for c in self.codeStringsByClass
			if not c["className"].startswith(self.pkgName)
		]

		# Collect all strings from removed classes
		removedStrings = set()
		for c in removedClasses:
			removedStrings.update(c["listOfStrings"])

		# Update codeStrings by removing those
		if self.codeStrings:
			beforeCount = len(self.codeStrings)
			self.codeStrings = [s for s in self.codeStrings if s not in removedStrings]
			afterCount = len(self.codeStrings)
			print("--- 🔨 Strings before filtering : {}".format(beforeCount))
			print("--- 🔨 Strings after filtering  : {}".format(afterCount))
		
		# Stats
		print("--- 🔨 Classes before filtering : {}".format(len(self.codeStringsByClass)))
		print("--- 🔨 Classes after filtering  : {}".format(len(keptClasses)))

		# Replace the old list with the filtered one
		self.codeStringsByClass = keptClasses