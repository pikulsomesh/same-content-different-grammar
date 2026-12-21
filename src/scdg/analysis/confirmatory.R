#!/usr/bin/env Rscript
# Registered confirmatory models for H1-H4 (prereg/PREREGISTRATION.md sections 5 and 7).
#
#   Rscript confirmatory.R <model_data_dir> <out.json>
#
# Inputs are written by scdg.analysis.export: <arm>_<tok>_verses.csv (verse-level log2 bits),
# <arm>_<tok>_languages.csv (language means), bible-cf_verses.csv / bible-cf_runs.csv
# (counterfactual arm) and spec.json (SESOI, blocks, controls, transform classes, bootstrap size).
#
# Linear mixed-effects models (LMMs) use lme4 with lmerTest (Satterthwaite degrees of freedom).
# Convergence fallback, in the registered order: default optimizer -> bobyqa -> Nelder-Mead ->
# drop the seed-within-language intercept -> drop the family intercept and add family as fixed
# effects. The model actually used is reported with every result.

suppressPackageStartupMessages({
  library(lme4)
  library(lmerTest)
  library(jsonlite)
})

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 2) stop("usage: Rscript confirmatory.R <model_data_dir> <out.json>")
dir <- args[1]
out_path <- args[2]
spec <- fromJSON(file.path(dir, "spec.json"), simplifyVector = TRUE)
set.seed(spec$seed)
S <- spec$sesoi
NB <- spec$n_boot
t_start <- Sys.time()

read_key <- function(key) {
  f <- spec$files[[key]]
  if (is.null(f)) return(NULL)
  read.csv(file.path(dir, f), stringsAsFactors = FALSE)
}

prep <- function(d) {
  if (is.null(d)) return(NULL)
  for (c in names(spec$kinds)) if (c %in% names(d) && spec$kinds[[c]] == "cat") d[[c]] <- factor(d[[c]])
  if ("word_order3" %in% names(d)) d$word_order3 <- relevel(factor(d$word_order3), ref = "SVO")
  if ("morphology" %in% names(d) && "fusional" %in% d$morphology)
    d$morphology <- relevel(factor(d$morphology), ref = "fusional")
  if ("script_type" %in% names(d) && "alphabet" %in% d$script_type)
    d$script_type <- relevel(factor(d$script_type), ref = "alphabet")
  if ("seed" %in% names(d) && "lang" %in% names(d)) d$lang_seed <- paste(d$lang, d$seed, sep = ":")
  if ("verse" %in% names(d)) d$verse <- factor(d$verse)
  d
}

ctrl <- spec$controls
rhs <- function(terms) {
  t <- c(terms, ctrl)
  if (length(t) == 0) "1" else paste(t, collapse = " + ")
}

# ---------------------------------------------------------------- fitting with the registered fallback
conv_ok <- function(fit, warns) {
  msgs <- c(fit@optinfo$conv$lme4$messages, warns)
  !any(grepl("converge|Hessian|eigenvalue|degenerate", msgs, ignore.case = TRUE))
}

fit_one <- function(f, data, REML, control, fun = lmerTest::lmer) {
  warns <- character(0)
  fit <- withCallingHandlers(
    tryCatch(fun(f, data = data, REML = REML, control = control), error = function(e) NULL),
    warning = function(w) { warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") },
    message = function(m) invokeRestart("muffleMessage"))
  list(fit = fit, warns = warns)
}

fit_lmm <- function(fixed, re, data, REML = TRUE) {
  # re: named character vector of random-intercept terms (names: verse, family, lang, seed, ...)
  steps <- list(
    list(desc = "default optimizer", re = re, ctrl = lmerControl(), extra = ""),
    list(desc = "bobyqa", re = re, ctrl = lmerControl(optimizer = "bobyqa"), extra = ""),
    list(desc = "Nelder-Mead", re = re, ctrl = lmerControl(optimizer = "Nelder_Mead"), extra = ""),
    list(desc = "dropped seed-within-language intercept", re = re[names(re) != "seed"],
         ctrl = lmerControl(optimizer = "bobyqa"), extra = ""),
    list(desc = "family as fixed effects", re = re[!names(re) %in% c("seed", "family")],
         ctrl = lmerControl(optimizer = "bobyqa"), extra = " + family"))
  last <- NULL
  for (s in steps) {
    if (s$desc == "dropped seed-within-language intercept" && !"seed" %in% names(re)) next
    if (s$desc == "family as fixed effects" && !"family" %in% names(re)) next
    if (length(s$re) == 0) {
      fit <- lm(as.formula(paste(fixed, s$extra)), data = data)
      return(list(fit = fit, used = paste(s$desc, "(ordinary least squares, no random effects left)"),
                  converged = TRUE, singular = FALSE))
    }
    f <- as.formula(paste(fixed, s$extra, "+", paste(s$re, collapse = " + ")))
    r <- fit_one(f, data, REML, s$ctrl)
    if (is.null(r$fit)) next
    last <- list(fit = r$fit, used = s$desc, converged = FALSE, singular = isSingular(r$fit))
    if (conv_ok(r$fit, r$warns)) {
      last$converged <- TRUE
      return(last)
    }
  }
  if (is.null(last)) stop(paste("no fallback step could fit", fixed))
  last
}

coef_row <- function(fit, term) {
  cs <- summary(fit)$coefficients
  if (!term %in% rownames(cs)) return(NULL)
  df <- if ("df" %in% colnames(cs)) cs[term, "df"] else df.residual(fit)
  list(term = term, est = unname(cs[term, "Estimate"]), se = unname(cs[term, "Std. Error"]), df = unname(df),
       p = unname(cs[term, ncol(cs)]))
}

tost <- function(r) {
  if (is.null(r)) return(list(verdict = "not estimable"))
  ci90 <- r$est + c(-1, 1) * qt(0.95, r$df) * r$se
  ci95 <- r$est + c(-1, 1) * qt(0.975, r$df) * r$se
  p_tost <- max(pt((r$est + S) / r$se, r$df, lower.tail = FALSE), pt((r$est - S) / r$se, r$df))
  verdict <- if (ci90[1] > -S && ci90[2] < S) "supported" else
    if ((ci95[1] > 0 || ci95[2] < 0) && abs(r$est) > S) "refuted" else "inconclusive"
  c(r, list(ci90 = ci90, ci95 = ci95, p_tost = p_tost, bounds = c(-S, S), pct_change = 100 * (2^r$est - 1),
            verdict = verdict))
}

model_info <- function(m) list(model_used = m$used, converged = m$converged, singular = m$singular,
                               n_obs = nobs(m$fit))

# Largest variance inflation factor among the model-matrix columns of `term`, at language level.
vif_term <- function(fixed_rhs, lang_data, term) {
  X <- model.matrix(as.formula(paste("~", fixed_rhs)), lang_data)[, -1, drop = FALSE]
  cols <- grep(paste0("^", term), colnames(X))
  if (ncol(X) < 2 || length(cols) == 0) return(1)
  max(sapply(cols, function(j) {
    r2 <- suppressWarnings(summary(lm(X[, j] ~ X[, -j]))$r.squared)
    if (r2 >= 1) Inf else 1 / (1 - r2)
  }))
}

RE_VERSE <- c(verse = "(1|verse)", family = "(1|family)", lang = "(1|lang)", seed = "(1|lang_seed)")

# Language-level model used for H3 and for bootstrap and leave-one-family-out robustness checks.
# Plain lme4 (no Satterthwaite step) because only point estimates and R^2 are needed; ML so that
# models with different fixed effects are comparable (prereg section 5, H3).
lang_fit <- function(fixed, d) {
  f <- as.formula(paste(fixed, "+ (1|family)"))
  r <- fit_one(f, d, FALSE, lmerControl(optimizer = "bobyqa"), fun = lme4::lmer)
  if (is.null(r$fit)) lm(as.formula(fixed), data = d) else r$fit
}
lang_coef <- function(fixed, d, term) {
  fit <- tryCatch(lang_fit(fixed, d), error = function(e) NULL)
  if (is.null(fit)) return(NA_real_)
  b <- if (inherits(fit, "lm")) coef(fit) else fixef(fit)
  if (term %in% names(b)) unname(b[term]) else NA_real_
}
# Two-stage family cluster bootstrap (paper review M4): resample families with replacement, then
# languages within each drawn family. A family drawn twice enters as two distinct families, so the
# family random intercept sees the resampled structure. Within-family stratification alone would keep
# the ~10 single-language families fixed in every draw and understate uncertainty.
family_boot <- function(d) {
  fams <- unique(as.character(d$family))
  drawn <- sample(fams, length(fams), replace = TRUE)
  parts <- lapply(seq_along(drawn), function(k) {
    rows <- which(as.character(d$family) == drawn[k])
    x <- d[rows[sample.int(length(rows), length(rows), replace = TRUE)], , drop = FALSE]
    x$family <- paste0(drawn[k], "#", k)
    x
  })
  do.call(rbind, parts)
}
robust_coef <- function(fixed, d, term, full_verdict_fun) {
  boot <- replicate(NB, lang_coef(fixed, family_boot(d), term))
  fams <- sort(unique(as.character(d$family)))
  lofo <- sapply(fams, function(f) lang_coef(fixed, d[d$family != f, , drop = FALSE], term))
  full <- lang_coef(fixed, d, term)
  # A family "drives" the result if dropping it moves the estimate across a TOST bound or across zero.
  crosses <- function(a, b) any(sign(c(a - S, a + S, a)) != sign(c(b - S, b + S, b)))
  flagged <- fams[!is.na(lofo) & sapply(lofo, function(x) crosses(full, x))]
  list(level = "language means, (1|family)", estimate = full,
       boot_ci95 = unname(quantile(boot, c(0.025, 0.975), na.rm = TRUE)),
       boot_ci90 = unname(quantile(boot, c(0.05, 0.95), na.rm = TRUE)), n_boot = NB,
       boot_failed = sum(is.na(boot)), lofo_range = range(lofo, na.rm = TRUE), lofo_flagged = I(flagged))  # I(): stays a JSON array with one family
}

res <- list(r_version = R.version.string, lme4 = as.character(packageVersion("lme4")),
            lmerTest = as.character(packageVersion("lmerTest")), sesoi = S)

vb <- prep(read_key("verses_bpe"))
vy <- prep(read_key("verses_byte"))
lb <- prep(read_key("languages_bpe"))
ly <- prep(read_key("languages_byte"))
blocks <- lapply(spec$blocks, as.character)
block_terms <- function(names) unlist(blocks[names])
risk <- spec$quality_risk_langs
writing <- blocks$writing
# Registered writing-block sensitivity refits (prereg section 6): named term lists used in place of `writing`.
writing_sens <- lapply(spec$writing_sensitivity, as.character)
# Languages with a "not coded" value on any block feature: dropped in the registered sensitivity analysis.
not_coded_langs <- if (is.null(lb)) character(0) else
  unique(unlist(lapply(unname(unlist(blocks)), function(c) if (c %in% names(lb)) as.character(lb$lang[as.character(lb[[c]]) == "not coded"]))))
res$not_coded_langs <- not_coded_langs

# ---------------------------------------------------------------- H1: word order (SOV vs SVO), tokenizer A
# Primary H1 and H2 models include the writing-system block (prereg PR 30: SOV languages are mostly
# abugida-script with high byte premium; script is not caused by word order or morphology).
h1_test <- function(d, extra = writing) {
  m <- fit_lmm(paste("y ~", rhs(c("word_order3", extra))), RE_VERSE, d)
  c(tost(coef_row(m$fit, "word_order3SOV")), model_info(m))
}
drop_langs <- function(d, langs) droplevels(d[!d$lang %in% langs, ])
if (!is.null(vb) && all(c("SOV", "SVO") %in% vb$word_order3)) {
  h1 <- list(claim = "SOV vs SVO changes final verse surprisal by less than 5%",
             data = "Bible arm, tokenizer A (bpe), final checkpoint; adjusted for the writing-system block",
             primary = h1_test(vb))
  h1$verdict <- h1$primary$verdict
  h1$vif <- vif_term(rhs(c("word_order3", writing)), lb, "word_order3")
  h1$secondary <- list(unadjusted = h1_test(vb, character(0)),
                       also_adjusted_for_morphology = h1_test(vb, c(writing, blocks$morphology)))
  if (!is.null(vy)) h1$secondary$tokenizer_B <- h1_test(vy)
  h1$robustness <- list(
    bootstrap_lofo = robust_coef(paste("y ~", rhs(c("word_order3", writing))), lb, "word_order3SOV"),
    without_quality_risk = if (length(risk)) h1_test(drop_langs(vb, risk)) else NULL,
    without_not_coded = if (length(not_coded_langs)) h1_test(drop_langs(vb, not_coded_langs)) else NULL,
    without_pre1950_editions = if (length(spec$pre1950_langs)) h1_test(drop_langs(vb, spec$pre1950_langs)) else NULL,
    exploratory_without_goldfish_bible = if (length(spec$goldfish_bible_langs)) h1_test(drop_langs(vb, spec$goldfish_bible_langs)) else NULL)
  if (length(writing_sens)) h1$robustness$writing_block <- lapply(writing_sens, function(w) h1_test(vb, w))
  res$H1 <- h1
} else res$H1 <- list(verdict = "not run", reason = "no Bible bpe data with SOV and SVO languages")

# ---------------------------------------------------------------- H2: agglutinative vs fusional, tokenizer B
h2_test <- function(d, extra = writing) {
  m <- fit_lmm(paste("y ~", rhs(c("morphology", extra))), RE_VERSE, d)
  c(tost(coef_row(m$fit, "morphologyagglutinative")), model_info(m))
}
if (!is.null(vy) && all(c("agglutinative", "fusional") %in% vy$morphology)) {
  h2 <- list(claim = "Agglutinative and fusional languages differ by less than 5% with byte-level input",
             data = "Bible arm, tokenizer B (bytes), final checkpoint; adjusted for the writing-system block",
             primary = h2_test(vy))
  h2$verdict <- h2$primary$verdict
  h2$secondary <- list()
  if ("flexivity" %in% names(vy) && sum(!is.na(vy$flexivity)) > 0) {
    # Continuous secondary (prereg PR 30): Grambank flexivity in place of morphological type, languages with
    # at least 10 coded Grambank features only.
    fx <- droplevels(vy[!is.na(vy$flexivity), ])
    mf <- fit_lmm(paste("y ~", rhs(c("flexivity", writing))), RE_VERSE, fx)
    r <- coef_row(mf$fit, "flexivity")
    if (!is.null(r)) r$ci95 <- r$est + c(-1, 1) * qt(0.975, r$df) * r$se
    h2$secondary$flexivity <- c(r, model_info(mf), list(n_langs = length(unique(fx$lang)),
                                                        unit = "log2 bits per unit flexivity (0-1)"))
  }
  if (!is.null(vb)) {
    h2$secondary$tokenizer_A <- h2_test(vb)
    both <- rbind(vb[, intersect(names(vb), names(vy))], vy[, intersect(names(vb), names(vy))])
    both$tokenizer <- relevel(factor(both$tokenizer), ref = "bpe")
    both$lang_tok <- paste(both$lang, both$tokenizer)
    both$lang_seed <- paste(both$lang_tok, both$seed)
    both$verse_tok <- paste(both$verse, both$tokenizer)
    re2 <- c(verse = "(1|verse)", verse_tok = "(1|verse_tok)", family = "(1|family)", lang = "(1|lang)",
             lang_tok = "(1|lang_tok)", seed = "(1|lang_seed)")
    m <- fit_lmm(paste("y ~", rhs(c("morphology * tokenizer", writing))), re2, both)
    gap_a <- coef_row(m$fit, "morphologyagglutinative")
    inter <- coef_row(m$fit, "morphologyagglutinative:tokenizerbyte")
    if (!is.null(gap_a) && !is.null(inter)) {
      s <- sign(gap_a$est)
      bound <- if (s >= 0) inter$est + qt(0.95, inter$df) * inter$se else inter$est - qt(0.95, inter$df) * inter$se
      shrinks <- if (s >= 0) bound < 0 else bound > 0
      h2$secondary$interaction <- c(list(gap_tokenizer_A = gap_a, change_under_bytes = inter,
                                         one_sided_95_bound = bound, gap_shrinks = shrinks), model_info(m))
    }
  }
  h2$robustness <- list(
    bootstrap_lofo = if (!is.null(ly)) robust_coef(paste("y ~", rhs(c("morphology", writing))), ly,
                                                   "morphologyagglutinative"),
    without_quality_risk = if (length(risk)) h2_test(drop_langs(vy, risk)) else NULL,
    without_not_coded = if (length(not_coded_langs)) h2_test(drop_langs(vy, not_coded_langs)) else NULL,
    without_pre1950_editions = if (length(spec$pre1950_langs)) h2_test(drop_langs(vy, spec$pre1950_langs)) else NULL,
    exploratory_without_goldfish_bible = if (length(spec$goldfish_bible_langs)) h2_test(drop_langs(vy, spec$goldfish_bible_langs)) else NULL,
    # Robustness check 5 (prereg PR 30): without the low-confidence morphological-type codings.
    without_low_confidence_morphology = if (length(spec$morph_low_confidence_langs))
      h2_test(drop_langs(vy, spec$morph_low_confidence_langs)) else NULL)
  if (length(writing_sens)) h2$robustness$writing_block <- lapply(writing_sens, function(w) h2_test(vy, w))
  res$H2 <- h2
} else res$H2 <- list(verdict = "not run", reason = "no Bible byte data with agglutinative and fusional languages")

# ---------------------------------------------------------------- registered low-power rule for H1 and H2
# DEVIATIONS 2026-12-21 (section 5 H1, H2): the realized writing-adjusted residual SD is reported with H1 and H2;
# if it exceeds 0.07, H1 and H2 are labelled low-powered (an inconclusive verdict is then expected, not evidence).
# Same quantity as sd_lang in power.R, which simulated language means y_l = beta * contrast + u_family + e_l with
# e_l ~ N(0, sd_lang^2 + sd_seed^2 / n_seeds) and fitted y ~ contrast + log_bp + script_type + controls + (1 | family)
# (REML): here that model is fitted to the realized language means, and the seed-noise share of a language mean
# (between-seed variance / number of seeds, pooled over languages) is removed from its residual variance.
LOW_POWER_SD <- 0.07
seed_noise_var <- function(v) {
  if (is.null(v) || !all(c("lang", "seed", "y") %in% names(v))) return(0)
  m <- aggregate(y ~ lang + seed, data = v, FUN = mean)
  s2 <- tapply(m$y, m$lang, var)
  n <- tapply(m$y, m$lang, length)
  ok <- is.finite(s2) & n > 1
  if (!any(ok)) 0 else mean(s2[ok] / n[ok])
}
residual_sd <- function(ld, vd, contrast) {
  fixed <- paste("y ~", rhs(c(contrast, writing)))
  r <- fit_one(as.formula(paste(fixed, "+ (1 | family)")), ld, TRUE, lmerControl(optimizer = "bobyqa"), fun = lme4::lmer)
  fit <- if (is.null(r$fit)) lm(as.formula(fixed), data = ld) else r$fit
  total <- sigma(fit)
  sn <- seed_noise_var(vd)
  list(value = sqrt(max(0, total^2 - sn)), residual_sd_language_means = total, seed_noise_var = sn,
       model = paste(fixed, if (is.null(r$fit)) "(OLS: mixed model failed)" else "+ (1 | family), REML"),
       n_langs = nrow(ld))
}
pw <- list(threshold = LOW_POWER_SD,
           rule = paste("H1 and H2 are labelled low-powered if the realized writing-adjusted residual SD exceeds 0.07",
                        "(computed for the H1 model, tokenizer A, and the H2 model, tokenizer B; the larger one is used)"))
if (!is.null(lb) && "primary" %in% names(res$H1))
  pw$H1 <- tryCatch(residual_sd(lb, vb, "word_order3"), error = function(e) NULL)
if (!is.null(ly) && "primary" %in% names(res$H2))
  pw$H2 <- tryCatch(residual_sd(ly, vy, "morphology"), error = function(e) NULL)
sds <- c(pw[["H1"]]$value, pw[["H2"]]$value)
pw$realized_sd <- if (any(is.finite(sds))) max(sds, na.rm = TRUE) else NA_real_
pw$low_powered <- any(sds > LOW_POWER_SD, na.rm = TRUE)
for (h in c("H1", "H2")) if ("primary" %in% names(res[[h]])) {
  res[[h]]$residual_sd <- if (is.null(pw[[h]])) NA_real_ else pw[[h]]$value
  res[[h]]$low_powered <- pw$low_powered
}
res$low_power_rule <- pw

# ---------------------------------------------------------------- H3: writing system vs grammatical blocks
r2m_adj <- function(fit, n) {
  if (inherits(fit, "lm")) {
    r2 <- summary(fit)$r.squared
    p <- length(coef(fit)) - 1
  } else {
    X <- getME(fit, "X")
    vf <- var(as.vector(X %*% fixef(fit)))
    vr <- sum(as.data.frame(VarCorr(fit))$vcov)
    r2 <- vf / (vf + vr)
    p <- ncol(X) - 1
  }
  1 - (1 - r2) * (n - 1) / (n - p - 1)
}
h3_gains <- function(d, bl = blocks) {
  n <- nrow(d)
  fit <- function(terms) lang_fit(paste("y ~", rhs(terms)), d)
  r0 <- r2m_adj(fit(character(0)), n)
  g <- sapply(names(bl)[lengths(bl) > 0], function(b) r2m_adj(fit(bl[[b]]), n) - r0)
  g
}
h3_D <- function(g) unname(g["writing"] - max(g[names(g) != "writing"]))
h3_run <- function(d, nb, bl = blocks) {
  g <- h3_gains(d, bl)
  boot <- replicate(nb, tryCatch(h3_D(h3_gains(family_boot(d), bl)), error = function(e) NA_real_))
  ci <- unname(quantile(boot, c(0.025, 0.975), na.rm = TRUE))
  verdict <- if (ci[1] > 0) "supported" else if (ci[2] < 0) "refuted" else "inconclusive"
  list(delta_adj_r2 = as.list(g), D = h3_D(g), ci95 = ci, n_boot = nb, boot_failed = sum(is.na(boot)),
       n_langs = nrow(d), verdict = verdict)
}
if (!is.null(lb) && length(blocks$writing) > 0 && sum(lengths(blocks[names(blocks) != "writing"])) > 0) {
  h3 <- list(claim = "The writing-system block adds more explained variance than any grammatical block",
             data = "Bible arm, tokenizer A, language means of log2 bits; y ~ controls + block + (1|family), ML",
             blocks = lapply(blocks, I), primary = h3_run(lb, NB))
  h3$verdict <- h3$primary$verdict
  bt <- unname(unlist(blocks))
  h3$vif_all_blocks <- as.list(setNames(sapply(bt, function(t) vif_term(rhs(bt), lb, t)), bt))
  if (!is.null(ly)) h3$secondary <- list(tokenizer_B = h3_run(ly, max(50, NB %/% 4)))
  h3$robustness <- list()
  if (length(not_coded_langs))
    h3$robustness$without_not_coded <- h3_run(drop_langs(lb, not_coded_langs), max(50, NB %/% 4))
  if (length(spec$bp_from_bible_langs))
    h3$robustness$without_bible_byte_premium <- h3_run(drop_langs(lb, spec$bp_from_bible_langs), max(50, NB %/% 4))
  if (length(writing_sens))
    h3$robustness$writing_block <- lapply(writing_sens, function(w) h3_run(lb, max(50, NB %/% 4), modifyList(blocks, list(writing = w))))
  res$H3 <- h3
} else res$H3 <- list(verdict = "not run", reason = "writing block or grammatical blocks missing from the language table")

# ---------------------------------------------------------------- secondary: relative to a compression baseline
# Reviewer C1 (prereg PR 30): H1-H3 refit on log2(neural bits) - log2(n-gram bits) per verse. y_ngram_char
# (character KN 5-gram) is the registered refit; y_ngram (byte 5-gram) is reported but is not script-neutral: in
# multi-byte scripts it sees fewer characters of context, so subtracting it partly removes script effects.
res$baseline_relative <- list()
for (col in as.character(unlist(spec$baselines))) {
  rel <- function(d) {
    if (is.null(d) || !col %in% names(d)) return(NULL)
    d$y <- d$y - d[[col]]
    droplevels(d[is.finite(d$y), ])
  }
  out_b <- list(outcome = paste("y -", col))
  rb <- rel(vb); ry <- rel(vy); rl <- rel(lb)
  if (!is.null(rb) && all(c("SOV", "SVO") %in% rb$word_order3)) out_b$H1 <- h1_test(rb)
  if (!is.null(ry) && all(c("agglutinative", "fusional") %in% ry$morphology)) out_b$H2 <- h2_test(ry)
  if (!is.null(rl) && "primary" %in% names(res$H3)) out_b$H3 <- h3_run(rl, max(50, NB %/% 4))
  out_b$n_langs <- if (is.null(rl)) 0 else nrow(rl)
  res$baseline_relative[[col]] <- out_b
}
# Dev-best checkpoint secondary (prereg PR 30): H1-H3 on test bits at each run's lowest-dev-loss checkpoint.
if (!is.null(vb) && "y_devbest" %in% names(vb)) {
  swap <- function(d) {
    if (is.null(d) || !"y_devbest" %in% names(d)) return(NULL)
    d$y <- d$y_devbest
    droplevels(d[is.finite(d$y), ])
  }
  db <- list()
  sb <- swap(vb); sy <- swap(vy); sl <- swap(lb)
  if (!is.null(sb) && all(c("SOV", "SVO") %in% sb$word_order3)) db$H1 <- h1_test(sb)
  if (!is.null(sy) && all(c("agglutinative", "fusional") %in% sy$morphology)) db$H2 <- h2_test(sy)
  if (!is.null(sl) && "primary" %in% names(res$H3)) db$H3 <- h3_run(sl, max(50, NB %/% 4))
  res$dev_best_checkpoint <- db
}

# ---------------------------------------------------------------- H4: counterfactual speed vs convergence
cf_all <- read_key("cf_verses")
cfr <- read_key("cf_runs")
RE4 <- c(verse = "(1|verse)", seed = "(1|seed)", run = "(1|run)")
SPEED_FRAC <- if (is.null(spec$speed_sesoi_frac)) 0.02 else spec$speed_sesoi_frac
prep_cf <- function(d) {
  d$verse <- factor(d$verse)
  d$seed <- factor(d$seed)
  d
}
# variant vs reference (identity by default) on one base: rows of both, is_v indicator, run = variant:seed
pair_data <- function(d, b, v, ref = spec$identity) {
  sub <- d[d$base == b & d$variant %in% c(ref, v), ]
  if (!all(c(ref, v) %in% sub$variant)) return(NULL)
  sub$is_v <- as.numeric(sub$variant == v)
  sub$run <- paste(sub$variant, sub$seed)
  sub
}
# Speed SESOI (prereg PR 30): 2% of the identity control's mean normalized AUC.
speed_threshold <- function(d, b) {
  idn <- d[d$base == b & d$variant == spec$identity, ]
  if (nrow(idn) == 0 || !all(is.finite(idn$auc))) return(NA_real_)
  SPEED_FRAC * mean(idn$auc)
}
one_sided <- function(r, thr, direction) {
  # direction "greater": lower one-sided 95% bound > +thr; "less": upper bound < -thr;
  # "not_greater" (non-inferiority): upper bound < +thr.
  if (is.null(r) || !is.finite(thr)) return(list(verdict = "not estimable"))
  q <- qt(0.95, r$df)
  lo <- r$est - q * r$se
  hi <- r$est + q * r$se
  pass <- switch(direction, greater = lo > thr, less = hi < -thr, not_greater = hi < thr)
  c(r, list(direction = direction, threshold = thr, bound95_one_sided = if (direction == "greater") lo else hi,
            verdict = if (pass) "supported" else "not supported"))
}

if (!is.null(cf_all)) {
  cf_all <- prep_cf(cf_all)
  cf <- cf_all[cf_all$tokenizer == spec$primary_tokenizer, ]
  rows <- list()
  for (b in sort(unique(cf$base))) {
    if (!any(cf$base == b & cf$variant == spec$identity)) next
    thr <- speed_threshold(cf, b)
    for (v in setdiff(sort(unique(cf$variant[cf$base == b])), spec$identity)) {
      sub <- pair_data(cf, b, v)
      # (1|variant:seed) keeps verses from acting as independent replicates of one run (prereg PR 30).
      m1 <- fit_lmm("y ~ is_v", RE4, sub)
      s1 <- tost(coef_row(m1$fit, "is_v"))
      cls <- spec$transforms[[paste0(b, "/", v)]]
      row <- list(base = b, variant = v, class = if (is.null(cls)) "exploratory (unregistered)" else cls,
                  step1 = c(s1, model_info(m1)), converges = identical(s1$verdict, "supported"),
                  speed_threshold = thr)
      if (all(is.finite(sub$auc))) {
        m2 <- fit_lmm("auc ~ is_v", RE4, sub)
        row$step2 <- c(coef_row(m2$fit, "is_v"), model_info(m2), list(level = "verse"))
      } else if (!is.null(cfr)) {
        rr <- cfr[cfr$tokenizer == spec$primary_tokenizer & cfr$base == b & cfr$variant %in% c(v, spec$identity), ]
        rr$is_v <- as.numeric(rr$variant == v)
        row$step2 <- c(coef_row(lm(auc_norm ~ is_v, rr), "is_v"),
                       list(level = "run (per-verse curves not logged)"))
        row$speed_threshold <- SPEED_FRAC * mean(rr$auc_norm[rr$is_v == 0])
      }
      rows[[length(rows) + 1]] <- row
    }
  }
  conf <- which(sapply(rows, function(r) r$class == "confirmatory"))
  tested <- conf[sapply(rows[conf], function(r) r$converges && !is.null(r$step2$est))]
  if (length(tested)) {
    ps <- sapply(rows[tested], function(r) r$step2$p)
    adj <- p.adjust(ps, method = "holm")
    m <- length(tested)
    rk <- rank(ps, ties.method = "first")
    for (k in seq_along(tested)) {
      # Holm-adjusted CI: the k-th smallest p is tested at alpha / (m - k + 1); the CI uses the same level.
      st <- rows[[tested[k]]]$step2
      lev <- 0.05 / (m - rk[k] + 1)
      ci <- st$est + c(-1, 1) * qt(1 - lev / 2, st$df) * st$se
      rows[[tested[k]]]$step2$p_holm <- adj[k]
      rows[[tested[k]]]$step2$ci_holm <- ci
      rows[[tested[k]]]$step2$ci_holm_level <- 1 - lev
    }
  }
  for (k in seq_along(rows)) {
    r <- rows[[k]]
    st <- r$step2
    beyond <- !is.null(st$ci_holm) && is.finite(r$speed_threshold) &&
      (st$ci_holm[1] > r$speed_threshold || st$ci_holm[2] < -r$speed_threshold)
    rows[[k]]$beyond_speed_sesoi <- beyond
    rows[[k]]$speed_effect <- !is.null(st$p_holm) && st$p_holm < 0.05 && beyond
  }
  n_conf <- length(conf)
  pass_both <- sum(sapply(rows[conf], function(r) isTRUE(r$speed_effect)))
  all_conv <- n_conf > 0 && all(sapply(rows[conf], function(r) r$converges))
  verdict <- if (pass_both > 0) "supported" else if (all_conv) "refuted" else "inconclusive"

  # Signed predictions (registered, one-sided, same speed SESOI; prereg PR 30).
  sg <- spec$h4_signed
  signed <- list()
  if (!is.null(sg) && all(is.finite(cf$auc))) {
    b <- sg$base
    thr <- speed_threshold(cf, b)
    d1 <- pair_data(cf, b, sg$sov)
    nr <- function(v) list(verdict = "not run", reason = paste0("no ", b, "-cf-", v, " runs in the Bible counterfactual arm"))
    signed$sov_slower_than_identity <- if (is.null(d1)) nr(sg$sov) else
      c(list(claim = "core SOV English learns slower than identity"),
        one_sided(coef_row(fit_lmm("auc ~ is_v", RE4, d1)$fit, "is_v"), thr, "greater"))
    d2 <- pair_data(cf, b, sg$harmonic, ref = sg$sov)
    signed$harmonic_no_slower_than_sov <- if (is.null(d2)) nr(sg$harmonic) else
      c(list(claim = "consistent head-final English learns no slower than core SOV English"),
        one_sided(coef_row(fit_lmm("auc ~ is_v", RE4, d2)$fit, "is_v"), thr, "not_greater"))
    four <- c(spec$identity, sg$sov, sg$case, sg$sov_case)
    d3 <- cf[cf$base == b & cf$variant %in% four, ]
    if (all(four %in% d3$variant)) {
      d3$sov <- as.numeric(d3$variant %in% c(sg$sov, sg$sov_case))
      d3$case <- as.numeric(d3$variant %in% c(sg$case, sg$sov_case))
      d3$run <- paste(d3$variant, d3$seed)
      signed$case_reduces_sov_cost <- c(list(claim = "case marking reduces the SOV speed cost (negative interaction)"),
        one_sided(coef_row(fit_lmm("auc ~ sov * case", RE4, d3)$fit, "sov:case"), thr, "less"))
    } else signed$case_reduces_sov_cost <- nr(paste(setdiff(four, d3$variant), collapse = ", "))
  }
  res$H4 <- list(claim = "At least one information-preserving transform converges within 5% but changes learning speed",
                 data = "Bible counterfactual arm, tokenizer A, each transform vs its parse-and-relinearize identity control",
                 speed_sesoi = paste0("Holm-adjusted CI of the AUC difference entirely beyond +/-", 100 * SPEED_FRAC,
                                      "% of the identity control's mean normalized AUC"),
                 n_confirmatory = n_conf, n_pass_both = pass_both, verdict = verdict, transforms = rows,
                 signed = signed)

  # ---------------------------------------------------------------- H2b: Turkish fusionalized vs identity
  hb <- spec$h2b
  h2b_test <- function(d) {
    sub <- pair_data(d, hb$base, hb$variant)
    if (is.null(sub)) return(NULL)
    m <- fit_lmm("y ~ is_v", RE4, sub)
    c(tost(coef_row(m$fit, "is_v")), model_info(m), list(n_seeds = length(unique(sub$seed))))
  }
  if (!is.null(hb)) {
    p <- h2b_test(cf)
    if (is.null(p)) res$H2b <- list(verdict = "not run", reason = paste0("no ", hb$base, "-cf-", hb$variant, " and identity runs"))
    else {
      res$H2b <- list(claim = "Fusionalizing Turkish changes final surprisal by less than 5%",
                      data = "Bible counterfactual arm, Turkish fusionalized vs Turkish identity, tokenizer A",
                      primary = p, verdict = p$verdict)
      sy <- cf_all[cf_all$tokenizer == spec$control_tokenizer, ]
      if (nrow(sy)) res$H2b$secondary <- list(tokenizer_B = h2b_test(sy))
    }
  }
} else {
  res$H4 <- list(verdict = "not run", reason = "no counterfactual runs with an identity control")
  res$H2b <- list(verdict = "not run", reason = "no counterfactual runs")
}

# ---------------------------------------------------------------- coding sensitivity (prereg section 7)
recode <- function(d, cs) {
  if (is.null(d)) return(NULL)
  hit <- d$lang %in% cs$langs
  if (!is.null(cs$values)) {
    # per-language alternative codings (linguist reviews, features_coded.csv *_alt columns)
    vals <- unlist(cs$values)
    vals <- vals[!is.na(vals)]
    v <- as.character(d[[cs$column]])
    v[hit] <- vals[as.character(d$lang[hit])]
    d[[cs$column]] <- v
  } else if (cs$column == "family") {
    d$family <- as.character(d$family)
    d$family[hit] <- paste0("own:", d$lang[hit])
  } else {
    v <- as.character(d[[cs$column]])
    v[hit] <- cs$value
    d[[cs$column]] <- if (is.factor(d[[cs$column]])) factor(v) else v
  }
  prep(d)
}
cs_list <- spec$coding_sensitivity
if (!is.null(cs_list) && length(cs_list) > 0) {
  if (is.data.frame(cs_list)) cs_list <- lapply(seq_len(nrow(cs_list)), function(i) as.list(cs_list[i, ]))
  used <- c("family", "lang", unname(unlist(blocks)), "word_order3", ctrl)
  base_v <- list(H1 = res$H1$verdict, H2 = res$H2$verdict, H3 = res$H3$verdict)
  res$coding_sensitivity <- lapply(cs_list, function(cs) {
    cs$langs <- unlist(cs$langs)
    out <- list(name = cs$name, langs = cs$langs, column = cs$column, value = cs$value)
    if (!cs$column %in% used) {
      out$note <- "column is not in any registered H1-H3 model; no refit needed"
      return(out)
    }
    v <- list()
    if (!is.null(vb) && "primary" %in% names(res$H1)) v$H1 <- h1_test(recode(vb, cs))$verdict
    if (!is.null(vy) && "primary" %in% names(res$H2)) v$H2 <- h2_test(recode(vy, cs))$verdict
    if (!is.null(lb) && "primary" %in% names(res$H3)) v$H3 <- h3_run(recode(lb, cs), max(50, NB %/% 4))$verdict
    out$verdicts <- v
    out$flipped <- names(v)[sapply(names(v), function(h) !identical(v[[h]], base_v[[h]]))]
    out
  })
}

# ---------------------------------------------------------------- H1b: English SOV vs identity across UN sizes
un_all <- read_key("un_cf")
un <- if (is.null(un_all)) NULL else un_all[un_all$variant %in% c(spec$identity, "sov"), ]
if (!is.null(un)) {
  un$document <- factor(un$document)
  un$seed <- factor(un$seed)
  un$is_v <- as.numeric(un$variant == "sov")
  un$run <- paste(un$variant, un$seed, un$size_mb)
  sizes <- sort(unique(un$size_mb))
  un$l2size <- log2(un$size_mb)
  un$seed_size <- paste(un$seed, un$size_mb)
  seeds_per_size <- tapply(un$seed, un$size_mb, function(s) length(unique(s)))
  # Sizes with a single seed (UN 500 MB for now, prereg PR 30) get their contrast from one joint model
  # across sizes, so the run-level variance comes from the multi-seed tiers (assumes it is equal).
  joint <- NULL
  if (any(seeds_per_size < 2)) {
    un$size_f <- factor(un$size_mb)
    joint <- fit_lmm("y ~ 0 + size_f + size_f:is_v", c(document = "(1|document)", seed = "(1|seed_size)", run = "(1|run)"), un)
  }
  per <- lapply(sizes, function(sz) {
    if (seeds_per_size[[as.character(sz)]] >= 2) {
      d <- un[un$size_mb == sz, ]
      m <- fit_lmm("y ~ is_v", c(document = "(1|document)", seed = "(1|seed)", run = "(1|run)"), d)
      c(list(size_mb = sz, provisional = FALSE), tost(coef_row(m$fit, "is_v")), model_info(m))
    } else {
      term <- paste0("size_f", sz, ":is_v")
      c(list(size_mb = sz, provisional = TRUE,
             note = "one seed at this size: contrast from the joint model across sizes"),
        tost(coef_row(joint$fit, term)), model_info(joint))
    }
  })
  ms <- fit_lmm("y ~ is_v * l2size", c(document = "(1|document)", seed = "(1|seed_size)", run = "(1|run)"), un)
  slope <- coef_row(ms$fit, "is_v:l2size")
  if (!is.null(slope)) slope$ci95 <- slope$est + c(-1, 1) * qt(0.975, slope$df) * slope$se
  all_pass <- all(sapply(per, function(r) identical(r$verdict, "supported")))
  any_ref <- any(sapply(per, function(r) identical(r$verdict, "refuted")))
  res$H1b <- list(claim = "English SOV relinearization costs less than 5% at every UN data size",
                  data = "UN arm, English, SOV vs identity, tokenizer A", per_size = per,
                  slope_per_doubling = c(slope, model_info(ms)),
                  provisional = any(seeds_per_size < 2),
                  verdict = if (all_pass) "supported" else if (any_ref) "refuted" else "inconclusive")
  # Positive control (registered): local shuffle vs identity at the largest size. H1b counts as evidence of no
  # word-order cost only if the shuffle's cost there has a 95% CI above +SESOI; otherwise H1b is uninformative.
  un_vs <- function(v, sz) {
    dv <- un_all[un_all$variant %in% c(spec$identity, v), ]
    d <- dv[dv$size_mb == sz, ]
    if (!all(c(spec$identity, v) %in% d$variant)) return(NULL)
    d$document <- factor(d$document)
    d$seed <- factor(d$seed)
    d$is_v <- as.numeric(d$variant == v)
    d$run <- paste(d$variant, d$seed)
    n_seeds <- length(unique(d$seed))
    if (n_seeds >= 2) {
      m <- fit_lmm("y ~ is_v", c(document = "(1|document)", seed = "(1|seed)", run = "(1|run)"), d)
      return(c(list(size_mb = sz, n_seeds = n_seeds, provisional = FALSE), tost(coef_row(m$fit, "is_v")), model_info(m)))
    }
    # One seed at this size (UN 500 MB for now): a single run per variant cannot estimate run-to-run variance, so,
    # as for the SOV contrast, take the contrast from a joint model across sizes that borrows the run-level
    # variance from the multi-seed tiers (prereg H1b, single seed at 500 MB). Without other tiers the CI is
    # document-level only and understates uncertainty.
    multi <- tapply(dv$seed, dv$size_mb, function(s) length(unique(s)))
    if (any(multi >= 2) && length(unique(dv$size_mb)) > 1) {
      dv$document <- factor(dv$document)
      dv$seed <- factor(dv$seed)
      dv$is_v <- as.numeric(dv$variant == v)
      dv$size_f <- factor(dv$size_mb)
      dv$run <- paste(dv$variant, dv$seed, dv$size_mb)
      dv$seed_size <- paste(dv$seed, dv$size_mb)
      m <- fit_lmm("y ~ 0 + size_f + size_f:is_v",
                   c(document = "(1|document)", seed = "(1|seed_size)", run = "(1|run)"), dv)
      return(c(list(size_mb = sz, n_seeds = 1L, provisional = TRUE,
                    note = "one seed at this size: contrast from the joint model across sizes"),
               tost(coef_row(m$fit, paste0("size_f", sz, ":is_v"))), model_info(m)))
    }
    m <- fit_lmm("y ~ is_v", c(document = "(1|document)"), d)
    c(list(size_mb = sz, n_seeds = 1L, provisional = TRUE,
           note = "one seed and no multi-seed tier: document-level CI only, no seed or run variance"),
      tost(coef_row(m$fit, "is_v")), model_info(m))
  }
  pc_name <- if (is.null(spec$positive_control)) "localshuffle" else spec$positive_control
  pc <- un_vs(pc_name, max(sizes))
  if (is.null(pc)) {
    res$H1b$positive_control <- list(verdict = "not run", variant = pc_name)
    res$H1b$informative <- NA
  } else {
    pc$variant <- pc_name
    pc$pass <- pc$ci95[1] > S
    res$H1b$positive_control <- pc
    res$H1b$informative <- pc$pass
    if (!pc$pass && identical(res$H1b$verdict, "supported")) res$H1b$verdict <- "uninformative"
  }
  res$H1b$consistent_head_final <- lapply(sizes, function(sz) un_vs("consistent_head_final", sz))
} else res$H1b <- list(verdict = "not run", reason = "no UN English identity/sov runs")

res$seconds <- as.numeric(difftime(Sys.time(), t_start, units = "secs"))
writeLines(toJSON(res, auto_unbox = TRUE, digits = NA, na = "null", null = "null", pretty = TRUE), out_path)
