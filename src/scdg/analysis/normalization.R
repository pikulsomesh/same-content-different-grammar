#!/usr/bin/env Rscript
# Exploratory (not registered): H1, H2 and H3 primary models refit with the outcome normalized per verse,
# character, whitespace word and UTF-8 byte (scdg.analysis.normalization).
#
#   Rscript normalization.R <model_dir> <out.json>
#
# The fitting functions are taken from confirmatory.R itself (its top-level function definitions and the
# random-effect structure RE_VERSE), so a refit here uses exactly the registered model code; only the outcome
# column changes. H3's family bootstrap uses spec$n_boot draws (fewer than registered, to keep the build short).

suppressPackageStartupMessages({
  library(lme4)
  library(lmerTest)
  library(jsonlite)
})

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 2) stop("usage: Rscript normalization.R <model_dir> <out.json>")
dir <- args[1]
out_path <- args[2]
spec <- fromJSON(file.path(dir, "normalization_spec.json"), simplifyVector = TRUE)
set.seed(spec$seed)
S <- spec$sesoi
NB <- spec$n_boot
ctrl <- spec$controls
blocks <- lapply(spec$blocks, as.character)
writing <- blocks$writing

# Load every top-level `name <- function(...)` from confirmatory.R, plus RE_VERSE, without running its analyses.
exprs <- parse(spec$confirmatory_script, keep.source = FALSE)
for (e in exprs) {
  if (is.call(e) && identical(e[[1]], as.name("<-")) && is.name(e[[2]])) {
    rhs_e <- e[[3]]
    if ((is.call(rhs_e) && identical(rhs_e[[1]], as.name("function"))) || identical(as.character(e[[2]]), "RE_VERSE"))
      eval(e, envir = globalenv())
  }
}
for (f in c("fit_lmm", "tost", "coef_row", "model_info", "rhs", "prep", "h1_test", "h2_test", "h3_run"))
  if (!exists(f)) stop(paste("confirmatory.R no longer defines", f))

read_key <- function(key) {
  f <- spec$files[[key]]
  if (is.null(f)) return(NULL)
  prep(read.csv(file.path(dir, f), stringsAsFactors = FALSE))
}
vb <- read_key("verses_bpe")
vy <- read_key("verses_byte")
lb <- read_key("languages_bpe")

with_y <- function(d, norm) {
  if (is.null(d)) return(NULL)
  col <- paste0("y_", norm)
  d$y <- d[[col]]
  d <- droplevels(d[!is.na(d$y), ])
  d
}
safe <- function(expr) tryCatch(expr, error = function(e) list(verdict = "failed", error = conditionMessage(e)))

fits <- list()
for (norm in spec$normalizations) {
  r <- list()
  b <- with_y(vb, norm)
  if (!is.null(b) && all(c("SOV", "SVO") %in% b$word_order3)) {
    r$H1 <- safe(h1_test(b))
    r$H1$n_langs <- length(unique(b$lang))
  }
  y <- with_y(vy, norm)
  if (!is.null(y) && all(c("agglutinative", "fusional") %in% y$morphology)) {
    r$H2 <- safe(h2_test(y))
    r$H2$n_langs <- length(unique(y$lang))
  }
  l <- with_y(lb, norm)
  if (!is.null(l) && nrow(l) > 5) r$H3 <- safe(h3_run(l, NB))
  fits[[norm]] <- r
}

out <- list(label = "exploratory (not registered)", sesoi = S, n_boot = NB, fits = fits,
            r_version = R.version.string)
writeLines(toJSON(out, auto_unbox = TRUE, digits = NA, null = "null", na = "null"), out_path)
