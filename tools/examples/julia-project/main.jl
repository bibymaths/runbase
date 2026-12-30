# Example julia-project tool: statistics of a series of numbers.
#
#     julia --project=. main.jl --values 1,2,3.5
#
# Writes stats.json in the current folder (the job's working folder).
# Base Julia only, so the Manifest has no packages; a real tool's Manifest.toml
# pins its packages.

function option(args, name)
    at = findfirst(==("--" * name), args)
    (at === nothing || at == length(args)) && error("usage: main.jl --values 1,2,3")
    return args[at + 1]
end

values = parse.(Float64, split(option(ARGS, "values"), ","))
n = length(values)
mean = sum(values) / n
variance = n > 1 ? sum((values .- mean) .^ 2) / (n - 1) : 0.0
sorted = sort(values)
median = isodd(n) ? sorted[(n + 1) ÷ 2] : (sorted[n ÷ 2] + sorted[n ÷ 2 + 1]) / 2

open("stats.json", "w") do io
    println(io, "{\"n\": $n, \"mean\": $mean, \"median\": $median, \"sd\": $(sqrt(variance))}")
end
println("n = $n, mean = $mean")
