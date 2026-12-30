package example;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Example jar tool: count the words and characters of a text.
 *
 * <pre>java -jar word-count.jar --text "some text"</pre>
 *
 * Writes stats.json in the current folder (the job's working folder).
 */
public final class WordCount {
    private WordCount() {}

    public static void main(String[] args) throws IOException {
        String text = null;
        for (int i = 0; i < args.length; i++) {
            if (args[i].equals("--text") && i + 1 < args.length) {
                text = args[++i];
            } else {
                System.err.println("unknown option: " + args[i]);
                System.exit(2);
            }
        }
        if (text == null) {
            System.err.println("usage: word-count --text TEXT");
            System.exit(2);
        }
        String trimmed = text.strip();
        int words = trimmed.isEmpty() ? 0 : trimmed.split("\\s+").length;
        int characters = text.codePointCount(0, text.length());
        String json = String.format("{\"words\": %d, \"characters\": %d}%n", words, characters);
        Files.writeString(Path.of("stats.json"), json, StandardCharsets.UTF_8);
        System.out.println(words + " words");
    }
}
