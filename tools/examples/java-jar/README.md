# Example: a Java tool (`jar`)

`WordCount` counts the words of a text and writes `stats.json`. The worker
builds it with Maven before each job, in a copy of this folder under
`<storage>/builds/example-java-jar/`, so this folder stays clean, then runs:

```bash
java -Xmx256m -jar <build>/target/word-count-0.1.0.jar --text "..."
```

| Field | Meaning |
|---|---|
| `source_reference` | a `.jar` file to run as it is, or a project folder with `pom.xml` (Maven), or `build.gradle(.kts)` (Gradle; its `gradlew` when there is one) |
| `entrypoint` | optional, for a project: the jar, relative to the project; default the one jar in `target/` or `build/libs/` |
| `package_name` | optional: a main class, run with `-cp` instead of `-jar` |
| `resource_defaults_json.java_options` | JVM options; default `["-Xmx1g"]` |

Any JVM language works the same way: set `runtime_type` to `kotlin`,
`scala` or `clojure`.

The JVM has to fit in the job's memory limit (`JOB_MEMORY_LIMIT_MB`, or
the tool's `memory_mb`). It sizes its heap from the machine's memory unless
told otherwise, which is why a heap option is always passed.

Register it: `cd apps/api && uv run python -m app.tools register ../../tools/examples/java-jar`.
