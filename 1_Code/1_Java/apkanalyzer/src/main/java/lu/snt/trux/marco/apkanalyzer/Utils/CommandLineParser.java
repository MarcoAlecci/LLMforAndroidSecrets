package lu.snt.trux.marco.apkanalyzer.Utils;

public class CommandLineParser {

    // Options
    public String APK_PATH;
    public String ANDROID_PATH;

    /**
     * Parses command line arguments and sets class variables accordingly.
     *
     * Validates the provided arguments and sets class variables based on the parsed arguments.
     * Prints error messages for invalid arguments and starting message upon successful parsing.
     *
     * @param args The command line arguments to be parsed.
     * @return true if the arguments are parsed successfully, false otherwise.
     */
    public boolean parseArguments(String[] args) {
        // Print Error Message
        if (args.length < 4 || !args[0].equals("-a") || !args[2].equals("-p")) {
            System.out.println("--- ⚠️  Invalid command line arguments.");
            System.out.println("Usage: -a <APK_PATH> -p <ANDROID_PATH>");
            return false;
        }

        // Print Starting Message
        String formattedDateTime = java.time.LocalDateTime.now()
            .format(java.time.format.DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss"));
        System.out.println(String.format("⚡ Starting Apk Analyzer at %s ⚡\n", formattedDateTime));

        // Save command line options
        this.APK_PATH = args[1];
        this.ANDROID_PATH = args[3];

        return true;
    }
}
