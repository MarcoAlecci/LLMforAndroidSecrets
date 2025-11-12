package lu.snt.trux.marco.apkanalyzer;

import lu.snt.trux.marco.apkanalyzer.Utils.CommandLineParser;
import soot.Body;
import soot.Scene;
import soot.SootClass;
import soot.SootMethod;
import soot.Unit;
import soot.Value;
import soot.ValueBox;
import soot.jimple.Stmt;
import soot.jimple.StringConstant;
import soot.jimple.toolkits.callgraph.CallGraph;
import soot.jimple.toolkits.callgraph.Edge;
import soot.util.queue.QueueReader;

import java.io.BufferedWriter;
import java.io.FileWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.jordansamhi.androspecter.FlowdroidUtils;
import com.jordansamhi.androspecter.SootUtils;
import com.jordansamhi.androspecter.files.LibrariesManager;
import com.jordansamhi.androspecter.files.SystemManager;

public class Main {
    public static void main(String[] args) {
        
        // Parse Command Line Options 
        CommandLineParser cmdLineOptions = new CommandLineParser();
        if (!cmdLineOptions.parseArguments(args)) {
            System.exit(1); 
            }
       
        // Print configuration details
        System.out.println("--- ⭕ Configuration:");
        System.out.println("--- APK Path                 : " + cmdLineOptions.APK_PATH);
        System.out.println("--- Android SDK Path         : " + cmdLineOptions.ANDROID_PATH);

        //// FlowDroid Utils ////
        FlowdroidUtils fu = new FlowdroidUtils(cmdLineOptions.APK_PATH);
        String pkgName = fu.getPackageName();
        System.out.println("--- App Package Name         : " + pkgName);

        //// Soot Utils ////
        SootUtils su = new SootUtils();
        su.setupSoot(cmdLineOptions.ANDROID_PATH, cmdLineOptions.APK_PATH, true);
        
        //// Managers ////
        LibrariesManager libManager = LibrariesManager.v();
        SystemManager sysManager    = SystemManager.v();

        // To store strings and stats
        List<StringRecord> stringRecordsList = new ArrayList<>();
        int numClassesAnalyzed               = 0;
        int numClassesLibs                   = 0;
        int numClassesSystemLibs             = 0;
        int numClassesPkgNameSkipped         = 0;
        int totNumClasses                    = 0;

        //// 1. Extract all the Strings ////
        System.out.println("\n--- ⭕ Extracting Strings...");
        for (SootClass sc : Scene.v().getApplicationClasses()) {

            // New Class
            totNumClasses++;
            //System.out.println("--- 🔹 Analyzing class #" + totNumClasses + ": " + sc.getName());

            // Skip library + system classes
            if (libManager.isLibrary(sc)) {
                numClassesLibs++;
                //System.out.println("--- ⏩ Skipping class --> Library");
                continue;
            }
            if (sysManager.isSystemClass(sc)) {
                numClassesSystemLibs++;
                //System.out.println("--- ⏩ Skipping class --> System Library");
                continue;
            }

            // Skip if class is not part of the app’s package (Check Pkg Name)
            if (!sc.getName().startsWith(pkgName)) {
                numClassesPkgNameSkipped++;
                continue;
            }
          
            // Class is not skipped
            numClassesAnalyzed++;
           
            // Build class content while processing methods
            StringBuilder classContentBuilder = new StringBuilder();

            // Iterate over all methods
            for (SootMethod sm : sc.getMethods()) {
                if (!sm.isConcrete()) continue;
                try {
                    Body body = sm.retrieveActiveBody();
                    List<Unit> units = new ArrayList<>(body.getUnits());

                    // Append method body to class content
                    for (Unit u : units) {
                        classContentBuilder.append(u.toString()).append("\n");
                    }

                    // Capture method content
                    StringBuilder methodContentBuilder = new StringBuilder();
                    for (Unit u : units) {
                        methodContentBuilder.append(u.toString()).append("\n");
                    }
                    String methodContent = methodContentBuilder.toString();

                    // Look for strings
                    for (Unit unit : units) {
                        Stmt stmt = (Stmt) unit;
                        for (ValueBox val : stmt.getUseAndDefBoxes()) {
                            if (val.getValue() instanceof StringConstant) {
                                String s = ((StringConstant) val.getValue()).value;

                                // Add the string record (classContent is built so far)
                                stringRecordsList.add(
                                    new StringRecord(s, sc.getName(), sm.getName(), methodContent, classContentBuilder.toString())
                                );
                            }
                        }
                    }
                } 
                catch (Exception e) {
                    // Skip problematic methods
                }
            }
        }
            
        // Print Stats
        System.out.println("--- 📌 Results (Raw): ");
        System.out.println("--- N. Classes [Total]        : " + totNumClasses);
        System.out.println("--- N. Classes [Library]      : " + numClassesLibs);
        System.out.println("--- N. Classes [System]       : " + numClassesSystemLibs);
        System.out.println("--- N. Classes [PkgNameSkip]  : " + numClassesPkgNameSkipped);
        System.out.println("--- N. Classes [Analyzed]     : " + numClassesAnalyzed);
        System.out.println("--- N. Strings [Raw]          : " + stringRecordsList.size());

        //// 2. Cleaning Strings ////
        System.out.println("\n--- ⭕ Cleaning strings...");

        // To store filtered results
        Set<String> filteredStrings                     = new HashSet<>();
        List<StringRecord>  filteredStringRecordsList   = new ArrayList<>();

        // Clean the strings
        for (StringRecord rec : stringRecordsList) {
            String cleaned = sanitizeString(rec.string);
            if (cleaned != null) {
                filteredStrings.add(cleaned);
                filteredStringRecordsList.add(
                        new StringRecord(cleaned, rec.className, rec.methodName, rec.methodContent, rec.classContent)
                );
            }
        }

        // Print New Stats
        System.out.println("--- 📌 Results (Cleaned): ");
        System.out.println("--- N. Strings [Before]  : " + stringRecordsList.size());
        System.out.println("--- N. Strings [After]   : " + filteredStrings.size());

        // Save text + JSON files in the same folder as the APK
        Path apkPath = Paths.get(cmdLineOptions.APK_PATH);
        String apkFileName = apkPath.getFileName().toString();
        String baseName = apkFileName.endsWith(".apk")
            ? apkFileName.substring(0, apkFileName.length() - 4)
            : apkFileName;
        Path outputDir = apkPath.getParent();

        // Save text file with strings
        String outputFileName = baseName + "_strings.txt";
        Path outputFilePath = outputDir.resolve(outputFileName);
        try (BufferedWriter writer = new BufferedWriter(new FileWriter(outputFilePath.toFile()))) {
            for (String s : filteredStrings) {
            writer.write(s);
            writer.newLine();
            }
            System.out.println("\n--- 💾 Strings saved to file : " + outputFilePath);
        } 
        catch (IOException e) {
            e.printStackTrace();
        }

        // Save JSON file with detailed String Records
        String jsonFileName = baseName + "_strings.json";
        Path jsonFilePath = outputDir.resolve(jsonFileName);
        try (BufferedWriter writer = new BufferedWriter(new FileWriter(jsonFilePath.toFile()))) {
            Gson gson = new GsonBuilder().setPrettyPrinting().disableHtmlEscaping().create();
            writer.write(gson.toJson(filteredStringRecordsList));
            System.out.println("--- 💾 JSON saved to file    : " + jsonFilePath);
        } 
        catch (IOException e) {
            e.printStackTrace();
        }
    }

    // Helper Method:  to sanitize and filter strings
    public static String sanitizeString(String s) {
        if (s == null) return null;

        // Remove escape characters and trim
        String cleaned = s.replaceAll("\\\\n|\\n|\\\\t|\\t|\\\\r|\\r", " ")
                        .replaceAll("\\s+", " ")
                        .trim();

        // Filter too short strings
        if (cleaned.length() < 4) return null;

        // Filter if contains no letters or digits (only symbols)
        if (!cleaned.matches(".*[A-Za-z0-9].*")) return null;

        return cleaned;
    }

    // Helper Class: to store JSON records related to found Strings
    public static class StringRecord {
        String string;
        String className;
        String methodName;
        String methodContent;
        String classContent;

        public StringRecord(String string, String className, String methodName,
                            String methodContent, String classContent) {
            this.string             = string;
            this.className          = className;
            this.methodName         = methodName;
            this.methodContent      = methodContent;
            this.classContent       = classContent;
        }
    }
}