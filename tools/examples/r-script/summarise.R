# Example r-script tool: summary statistics of a list of numbers.
#
#   Rscript summarise.R --values 1,2,3.5
#
# Writes summary.json in the current folder (the job's working folder).
# Base R only, so the example's renv.lock has no packages; a real tool's
# lock file pins its CRAN or Bioconductor packages.

args <- commandArgs(trailingOnly = TRUE)
option <- function(name) {
  at <- match(paste0("--", name), args)
  if (is.na(at) || at == length(args)) stop("usage: summarise.R --values 1,2,3", call. = FALSE)
  args[[at + 1]]
}

values <- as.numeric(strsplit(option("values"), ",", fixed = TRUE)[[1]])
if (anyNA(values)) stop("--values must be numbers separated by commas", call. = FALSE)

stats <- c(n = length(values), mean = mean(values), median = median(values),
           sd = if (length(values) > 1) sd(values) else 0)
json <- paste0("{", paste(sprintf('"%s": %s', names(stats), format(stats, digits = 15,
               trim = TRUE)), collapse = ", "), "}\n")
writeLines(json, "summary.json", sep = "")
cat(sprintf("n = %d, mean = %s\n", length(values), format(mean(values))))
