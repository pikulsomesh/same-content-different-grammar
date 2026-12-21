# Power / error-rate simulation for H1 and H2 on the real language sample (reviewer item C3).
#
# Usage: Rscript power.R <languages.csv> <out.json> [n_sim] [seed]
#
# The registered H1/H2 models are verse-level mixed models, but every language is scored on the same
# verses, so the word-order / morphology contrast is identified only between languages: its standard
# error is set by the language-level residual (the (1|lang) variance plus seed noise / n_seeds) and the
# family intercept. We therefore simulate language means
#     y_l = beta * contrast_l + u_family + e_l,   e_l ~ N(0, sd_lang^2 + sd_seed^2 / n_seeds)
# and fit the language-level analogue of the registered model,
#     y ~ contrast + log_bp + script_type + translation_style + (1 | family),
# with lmerTest (Satterthwaite df). Writing-block and control coefficients do not affect the contrast's
# CI in a linear model, so they are set to 0 without loss of generality.
# Outputs, per grid cell: P(verdict = supported), P(refuted), median 90%/95% CI width.
suppressPackageStartupMessages({ library(lme4); library(lmerTest); library(jsonlite) })

args <- commandArgs(trailingOnly = TRUE)
lt <- read.csv(args[1], stringsAsFactors = FALSE)
out <- args[2]
NS <- if (length(args) >= 3) as.integer(args[3]) else 500
set.seed(if (length(args) >= 4) as.integer(args[4]) else 20261221)
S <- 0.070
N_SEEDS <- 3
SD_SEED <- 0.01

lt$word_order3 <- relevel(factor(ifelse(lt$word_order %in% c("SOV", "SVO"), lt$word_order, "other")), ref = "SVO")
lt$morphology <- relevel(factor(lt$morphology), ref = "fusional")
lt$script_type <- relevel(factor(lt$script_type), ref = "alphabet")
lt$translation_style <- factor(lt$translation_style)
lt$log_bp <- log(lt$byte_premium)
lt$family <- factor(lt$family)
fam_idx <- as.integer(lt$family)
nf <- nlevels(lt$family)

verdict <- function(est, se, df) {
  ci90 <- est + c(-1, 1) * qt(0.95, df) * se
  ci95 <- est + c(-1, 1) * qt(0.975, df) * se
  v <- if (ci90[1] > -S && ci90[2] < S) "supported" else
    if ((ci95[1] > 0 || ci95[2] < 0) && abs(est) > S) "refuted" else "inconclusive"
  list(v = v, w90 = diff(ci90), w95 = diff(ci95))
}

sim_cell <- function(contrast_col, term, beta, sd_lang, sd_fam) {
  x <- as.numeric(lt[[contrast_col]] == sub(paste0("^", contrast_col), "", term))
  f <- as.formula(paste("y ~", contrast_col, "+ log_bp + script_type + translation_style + (1 | family)"))
  res <- vector("list", NS)
  ok <- 0L
  for (i in seq_len(NS)) {
    d <- lt
    d$y <- beta * x + rnorm(nf, 0, sd_fam)[fam_idx] +
      rnorm(nrow(d), 0, sqrt(sd_lang^2 + SD_SEED^2 / N_SEEDS))
    fit <- suppressMessages(suppressWarnings(tryCatch(
      lmerTest::lmer(f, data = d, REML = TRUE, control = lmerControl(optimizer = "bobyqa")),
      error = function(e) NULL)))
    if (is.null(fit)) next
    cs <- summary(fit)$coefficients
    if (!term %in% rownames(cs)) next
    ok <- ok + 1L
    res[[ok]] <- verdict(cs[term, "Estimate"], cs[term, "Std. Error"], cs[term, "df"])
  }
  res <- res[seq_len(ok)]
  vs <- vapply(res, `[[`, "", "v")
  list(beta = beta, sd_lang = sd_lang, sd_fam = sd_fam, n_sim = ok,
       p_supported = mean(vs == "supported"), p_refuted = mean(vs == "refuted"),
       p_inconclusive = mean(vs == "inconclusive"),
       median_ci90_width = median(vapply(res, `[[`, 0, "w90")),
       median_ci95_width = median(vapply(res, `[[`, 0, "w95")))
}

grid <- expand.grid(sd_lang = c(0.03, 0.05, 0.075, 0.10, 0.15, 0.20), fam_ratio = c(0, 0.5), beta = c(0, S))
run <- function(col, term) lapply(seq_len(nrow(grid)), function(k) {
  g <- grid[k, ]
  sim_cell(col, term, g$beta, g$sd_lang, g$fam_ratio * g$sd_lang)
})
h1 <- run("word_order3", "word_order3SOV")
h2 <- run("morphology", "morphologyagglutinative")
design <- list(n_langs = nrow(lt), n_families = nf,
               n_sov = sum(lt$word_order3 == "SOV"), n_svo = sum(lt$word_order3 == "SVO"),
               n_agglutinative = sum(lt$morphology == "agglutinative"), n_fusional = sum(lt$morphology == "fusional"),
               sesoi = S, n_seeds = N_SEEDS, sd_seed = SD_SEED)
write_json(list(design = design, H1 = h1, H2 = h2,
                note = paste("sd_lang: language-level residual SD (log2 bits per verse) after writing-system",
                             "and translation-style adjustment; sd_fam = fam_ratio * sd_lang.",
                             "beta = 0 rows give P(supported | no true effect); beta = SESOI rows give the",
                             "false-equivalence rate at the boundary.")),
           out, auto_unbox = TRUE, pretty = TRUE, digits = 4)
