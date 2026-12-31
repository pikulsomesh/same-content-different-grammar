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
# Which natural-language arm the H1-H3 inputs come from ("Bible arm", or "Synthetic arm" for the prereg section 2
# replication); only used in the labels written to the output.
ARM_LABEL <- if (is.null(spec$arm_label)) "Bible arm" else spec$arm_label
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

# Registered singular-fit rule (prereg section 7, robustness 1; DEVIATIONS 2026-12-21 section 5 H3/6/7): if an LMM
# fit is singular (lme4 isSingular), it is refitted without the family term, the verdict comes from the refit, and
# both fits are reported. The returned list is the refit; the singular original is kept in $original.
fit_lmm <- function(fixed, re, data, REML = TRUE) {
  m <- fit_lmm_chain(fixed, re, data, REML)
  has_family <- tryCatch(grepl("(1|family)", gsub("[[:space:]]", "", deparse1(formula(m$fit))), fixed = TRUE),
                         error = function(e) FALSE)
  if (!isTRUE(m$singular) || !"family" %in% names(re) || !has_family)
    return(m)
  # Only a boundary estimate of the family variance is what dropping (1|family) addresses; a fit that is singular
  # because another term (e.g. seed within language) sits at zero keeps its family term and is reported as is.
  # (Code as frozen at prereg-v1; the prereg text says "any singular fit", see DEVIATIONS 2026-12-22.)
  fam_sd <- tryCatch(attr(lme4::VarCorr(m$fit)[["family"]], "stddev")[[1]], error = function(e) NA_real_)
  m$family_sd <- fam_sd
  if (is.finite(fam_sd) && fam_sd > 1e-4) {
    m$singular_rule <- "singular fit, but not in the family term (family SD > 0); kept as fitted"
    return(m)
  }
  m2 <- tryCatch(fit_lmm_chain(fixed, re[names(re) != "family"], data, REML), error = function(e) NULL)
  if (is.null(m2)) {
    m$singular_rule <- "singular fit; refit without the family term failed, verdict from the singular fit"
    return(m)
  }
  m2$original <- m
  m2$singular_rule <- "original fit singular: refitted without (1|family); verdict from the refit, both reported"
  m2
}

fit_lmm_chain <- function(fixed, re, data, REML = TRUE) {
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

model_info <- function(m) {
  out <- list(model_used = m$used, converged = m$converged, singular = m$singular, n_obs = nobs(m$fit))
  if (!is.null(m$singular_rule)) out$singular_rule <- m$singular_rule
  if (!is.null(m$family_sd)) out$family_sd <- m$family_sd
  out
}
# TOST on one coefficient of a fit_lmm result; under the singular-fit rule the singular original is reported beside.
test_term <- function(m, term) {
  out <- c(tost(coef_row(m$fit, term)), model_info(m))
  if (!is.null(m$original))
    out$singular_original_fit <- c(tost(coef_row(m$original$fit, term)), model_info(m$original))
  out
}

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
# Singular-fit rule (prereg section 7): a singular (1|family) fit is replaced by the fit without the family term (OLS).
lang_fit <- function(fixed, d) {
  f <- as.formula(paste(fixed, "+ (1|family)"))
  r <- fit_one(f, d, FALSE, lmerControl(optimizer = "bobyqa"), fun = lme4::lmer)
  if (is.null(r$fit) || isTRUE(tryCatch(isSingular(r$fit), error = function(e) FALSE))) lm(as.formula(fixed), data = d)
  else r$fit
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
# Wild cluster bootstrap at family level (prereg section 7, robustness 1; DEVIATIONS 2026-12-21): Rademacher weights
# drawn per family, OLS on language means with CR1 family-clustered standard errors. The p-value is the restricted
# wild cluster bootstrap-t (WCR, null coefficient imposed; Cameron, Gelbach and Miller 2008); the CIs are unrestricted
# bootstrap-t intervals (WCU). Replaces the percentile two-stage family bootstrap for the H1 and H2 coefficients,
# which under-covers with 17 families.
wild_cluster <- function(fixed, d, term, nb) {
  f <- as.formula(fixed)
  d <- d[complete.cases(d[, intersect(all.vars(f), names(d)), drop = FALSE]), , drop = FALSE]
  X <- model.matrix(f, d)
  y <- d$y
  q <- qr(X)
  X <- X[, q$pivot[seq_len(q$rank)], drop = FALSE]
  j <- which(colnames(X) == term)
  if (length(j) != 1 || ncol(X) >= nrow(X)) return(NULL)
  cl <- match(as.character(d$family), unique(as.character(d$family)))
  G <- max(cl)
  n <- nrow(X)
  k <- ncol(X)
  if (G < 3) return(NULL)
  XtXi <- solve(crossprod(X))
  crse <- function(yy) {
    b <- as.vector(XtXi %*% crossprod(X, yy))
    u <- as.vector(yy - X %*% b)
    S_g <- rowsum(X * u, cl)  # G x k: per-family score sums
    V <- XtXi %*% crossprod(S_g) %*% XtXi * (G / (G - 1)) * ((n - 1) / (n - k))
    list(b = b[j], se = sqrt(max(V[j, j], 0)))
  }
  full <- crse(y)
  if (!is.finite(full$se) || full$se <= 0) return(NULL)
  t0 <- full$b / full$se
  Xr <- X[, -j, drop = FALSE]
  fr <- as.vector(Xr %*% solve(crossprod(Xr), crossprod(Xr, y)))
  ur <- y - fr
  bu <- as.vector(XtXi %*% crossprod(X, y))
  fu <- as.vector(X %*% bu)
  uu <- y - fu
  tr <- tu <- rep(NA_real_, nb)
  for (i in seq_len(nb)) {
    w <- sample(c(-1, 1), G, replace = TRUE)[cl]
    a <- crse(fr + ur * w)
    if (is.finite(a$se) && a$se > 0) tr[i] <- a$b / a$se
    b2 <- crse(fu + uu * w)
    if (is.finite(b2$se) && b2$se > 0) tu[i] <- (b2$b - full$b) / b2$se
  }
  ci <- function(lev) unname(full$b - quantile(tu, c(1 - (1 - lev) / 2, (1 - lev) / 2), na.rm = TRUE) * full$se)
  list(method = "wild cluster bootstrap-t, Rademacher weights at family level, OLS on language means, CR1 SE",
       estimate_ols = full$b, se_cr1 = full$se, t = t0, p_wild = mean(abs(tr) >= abs(t0), na.rm = TRUE),
       ci95 = ci(0.95), ci90 = ci(0.90), n_boot = nb, n_families = G, boot_failed = sum(is.na(tr) | is.na(tu)))
}
robust_coef <- function(fixed, d, term, full_verdict_fun) {
  wb <- tryCatch(wild_cluster(fixed, d, term, NB), error = function(e) NULL)
  fams <- sort(unique(as.character(d$family)))
  lofo <- sapply(fams, function(f) lang_coef(fixed, d[d$family != f, , drop = FALSE], term))
  full <- lang_coef(fixed, d, term)
  # A family "drives" the result if dropping it moves the estimate across a TOST bound or across zero.
  crosses <- function(a, b) any(sign(c(a - S, a + S, a)) != sign(c(b - S, b + S, b)))
  flagged <- fams[!is.na(lofo) & sapply(lofo, function(x) crosses(full, x))]
  list(level = "language means, (1|family)", estimate = full,
       wild_cluster = wb,
       boot_ci95 = if (is.null(wb)) c(NA_real_, NA_real_) else wb$ci95,
       boot_ci90 = if (is.null(wb)) c(NA_real_, NA_real_) else wb$ci90,
       n_boot = NB, boot_failed = if (is.null(wb)) NB else wb$boot_failed,
       lofo_range = range(lofo, na.rm = TRUE), lofo_flagged = I(flagged))  # I(): stays a JSON array with one family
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
# An interim subset can be too thin for a test: one family only (byte runs early on), so no family intercept, or a
# predictor with a single level, so no contrast. Such a test is reported as not estimable instead of stopping every
# other one. The complete registered sample (17 families) has neither.
degenerate <- function(d, terms) {
  one_level <- function(v) v %in% names(d) && !is.numeric(d[[v]]) && length(unique(d[[v]])) < 2
  if (length(unique(d$family)) < 2) return("fewer than two families in the data")
  flat <- Filter(one_level, c(terms, ctrl))
  if (length(flat)) return(paste("only one level of", paste(flat, collapse = ", ")))
  NULL
}
# why: a reason string, or the error condition of a fit that failed after the registered fallback chain.
not_estimable <- function(why) list(verdict = "not estimable",
                                    reason = if (inherits(why, "condition")) conditionMessage(why) else why)
# A covariate that does not vary in a data subset (e.g. space separation among the byte-tokenizer languages, or a
# level lost when a robustness check drops languages) cannot be estimated and makes the model matrix fail. Such
# terms are left out of that fit only and listed under dropped_terms; the tested contrast is never dropped.
varies <- function(t, d) {
  vs <- all.vars(as.formula(paste("~", t)))
  all(vapply(vs, function(v) v %in% names(d) && length(unique(d[[v]][!is.na(d[[v]])])) > 1, logical(1)))
}
rhs_in <- function(contrast, terms, d) {
  t <- unique(c(terms, ctrl))
  keep <- vapply(t, varies, logical(1), d = d)
  list(rhs = paste(c(contrast, t[keep]), collapse = " + "), dropped = t[!keep])
}
lmm_test <- function(d, contrast, term, extra) {
  if (length(unique(d$family)) < 2) return(not_estimable("fewer than two families in the data"))
  r <- rhs_in(contrast, extra, d)
  out <- tryCatch(test_term(fit_lmm(paste("y ~", r$rhs), RE_VERSE, d), term), error = not_estimable)
  if (length(r$dropped)) out$dropped_terms <- I(r$dropped)
  out
}
h1_test <- function(d, extra = writing) lmm_test(d, "word_order3", "word_order3SOV", extra)
drop_langs <- function(d, langs) droplevels(d[!d$lang %in% langs, ])
if (!is.null(vb) && all(c("SOV", "SVO") %in% vb$word_order3)) {
  h1 <- list(claim = "SOV vs SVO changes final verse surprisal by less than 5%",
             data = paste0(ARM_LABEL, ", tokenizer A (bpe), final checkpoint; adjusted for the writing-system block"),
             primary = h1_test(vb))
  h1$verdict <- h1$primary$verdict
  h1$vif <- vif_term(rhs(c("word_order3", writing)), lb, "word_order3")
  h1$secondary <- list(unadjusted = h1_test(vb, character(0)),
                       also_adjusted_for_morphology = h1_test(vb, c(writing, blocks$morphology)))
  if (!is.null(vy)) h1$secondary$tokenizer_B <- h1_test(vy)
  h1$robustness <- list(
    bootstrap_lofo = robust_coef(paste("y ~", rhs_in("word_order3", writing, lb)$rhs), lb, "word_order3SOV"),
    without_quality_risk = if (length(risk)) h1_test(drop_langs(vb, risk)) else NULL,
    without_not_coded = if (length(not_coded_langs)) h1_test(drop_langs(vb, not_coded_langs)) else NULL,
    without_pre1950_editions = if (length(spec$pre1950_langs)) h1_test(drop_langs(vb, spec$pre1950_langs)) else NULL,
    exploratory_without_goldfish_bible = if (length(spec$goldfish_bible_langs)) h1_test(drop_langs(vb, spec$goldfish_bible_langs)) else NULL)
  if (length(writing_sens)) h1$robustness$writing_block <- lapply(writing_sens, function(w) h1_test(vb, w))
  res$H1 <- h1
} else res$H1 <- list(verdict = "not run", reason = "no Bible bpe data with SOV and SVO languages")

# ---------------------------------------------------------------- H2: agglutinative vs fusional, tokenizer B
h2_test <- function(d, extra = writing) lmm_test(d, "morphology", "morphologyagglutinative", extra)
if (!is.null(vy) && all(c("agglutinative", "fusional") %in% vy$morphology)) {
  h2 <- list(claim = "Agglutinative and fusional languages differ by less than 5% with byte-level input",
             data = paste0(ARM_LABEL, ", tokenizer B (bytes), final checkpoint; adjusted for the writing-system block"),
             primary = h2_test(vy))
  h2$verdict <- h2$primary$verdict
  h2$secondary <- list()
  if ("flexivity" %in% names(vy) && sum(!is.na(vy$flexivity)) > 0) {
    # Continuous secondary (prereg PR 30): Grambank flexivity in place of morphological type, languages with
    # at least 10 coded Grambank features only.
    fx <- droplevels(vy[!is.na(vy$flexivity), ])
    mf <- tryCatch(fit_lmm(paste("y ~", rhs_in("flexivity", writing, fx)$rhs), RE_VERSE, fx), error = not_estimable)
    if (is.null(mf$fit)) h2$secondary$flexivity <- mf else {
      r <- coef_row(mf$fit, "flexivity")
      if (!is.null(r)) r$ci95 <- r$est + c(-1, 1) * qt(0.975, r$df) * r$se
      h2$secondary$flexivity <- c(r, model_info(mf), list(n_langs = length(unique(fx$lang)),
                                                          unit = "log2 bits per unit flexivity (0-1)"))
    }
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
    m <- tryCatch(fit_lmm(paste("y ~", rhs_in("morphology * tokenizer", writing, both)$rhs), re2, both),
                  error = function(e) NULL)
    gap_a <- if (is.null(m)) NULL else coef_row(m$fit, "morphologyagglutinative")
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
    bootstrap_lofo = if (!is.null(ly)) robust_coef(paste("y ~", rhs_in("morphology", writing, ly)$rhs), ly,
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
    p <- sum(!is.na(coef(fit))) - 1  # aliased columns (a level absent from a bootstrap draw) carry no df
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
# H3 as registered (DEVIATIONS 2026-12-21, section 5 H3): an intersection-union test. For each grammatical block g,
# D_g = gain(writing) - gain(g); one-sided 95% lower bounds from a language-level bootstrap (primary; languages
# resampled with replacement, families kept); supported if every lower bound is above 0 (no multiplicity correction
# needed). Refuted if, after Holm correction across the blocks, some D_g has its upper bound below 0: the bootstrap
# p-value for D_g < 0 is the share of draws with D_g >= 0, Holm-adjusted; the Holm-compatible upper bound of the k-th
# smallest p is the 1 - alpha / (m - k + 1) quantile. The two-stage family bootstrap is a sensitivity check only.
h3_D <- function(g) {
  gram <- names(g)[names(g) != "writing"]
  setNames(unname(g["writing"] - g[gram]), gram)
}
lang_boot <- function(d) d[sample.int(nrow(d), nrow(d), replace = TRUE), , drop = FALSE]
h3_iut <- function(d, nb, bl, resample) {
  g <- h3_gains(d, bl)
  D <- h3_D(g)
  gram <- names(D)
  boot <- t(replicate(nb, tryCatch({
    x <- h3_D(h3_gains(resample(d), bl))
    if (all(gram %in% names(x))) x[gram] else rep(NA_real_, length(gram))
  }, error = function(e) rep(NA_real_, length(gram)))))
  if (length(gram) == 1) boot <- matrix(boot, ncol = 1)
  colnames(boot) <- gram
  ok <- stats::complete.cases(boot)
  B <- boot[ok, , drop = FALSE]
  alpha <- 0.05
  lower <- sapply(gram, function(b) unname(quantile(B[, b], alpha, na.rm = TRUE)))
  p_neg <- sapply(gram, function(b) (1 + sum(B[, b] >= 0)) / (nrow(B) + 1))  # H0: D_g >= 0
  p_holm <- p.adjust(p_neg, method = "holm")
  m <- length(gram)
  rk <- rank(p_neg, ties.method = "first")
  upper_holm <- sapply(seq_along(gram), function(i) unname(quantile(B[, gram[i]], 1 - alpha / (m - rk[i] + 1), na.rm = TRUE)))
  names(upper_holm) <- gram
  verdict <- if (nrow(B) == 0) "not estimable" else
    if (all(lower > 0)) "supported" else if (any(p_holm < alpha)) "refuted" else "inconclusive"
  list(delta_adj_r2 = as.list(g), D = as.list(D), lower95_one_sided = as.list(lower),
       p_one_sided_negative = as.list(p_neg), p_holm = as.list(p_holm), upper_holm = as.list(upper_holm),
       n_boot = nb, boot_failed = sum(!ok), n_langs = nrow(d), verdict = verdict)
}
h3_run <- function(d, nb, bl = blocks, ...) {
  why <- degenerate(d, unname(unlist(bl)))
  if (!is.null(why)) return(not_estimable(why))
  tryCatch(h3_run_(d, nb, bl, ...), error = not_estimable)
}
h3_run_ <- function(d, nb, bl = blocks, nb_family = 0) {
  out <- h3_iut(d, nb, bl, lang_boot)
  out$test <- "intersection-union: every D_g = gain(writing) - gain(g) has a one-sided 95% lower bound above 0"
  out$bootstrap <- "language-level (languages resampled with replacement)"
  if (nb_family > 0) {
    fs <- tryCatch(h3_iut(d, nb_family, bl, family_boot), error = function(e) NULL)
    if (!is.null(fs)) {
      fs$bootstrap <- "two-stage family cluster bootstrap (sensitivity)"
      out$family_bootstrap_sensitivity <- fs[c("lower95_one_sided", "p_holm", "upper_holm", "n_boot", "boot_failed",
                                               "verdict", "bootstrap")]
    }
  }
  out
}
if (!is.null(lb) && length(blocks$writing) > 0 && sum(lengths(blocks[names(blocks) != "writing"])) > 0) {
  h3 <- list(claim = "The writing-system block adds more explained variance than each grammatical block",
             data = paste0(ARM_LABEL, ", tokenizer A, language means of log2 bits; y ~ controls + block + (1|family), ML"),
             blocks = lapply(blocks, I), primary = h3_run(lb, NB, nb_family = max(50, NB %/% 4)))
  h3$verdict <- h3$primary$verdict
  bt <- unname(unlist(blocks))
  h3$vif_all_blocks <- as.list(setNames(sapply(bt, function(t) vif_term(rhs(bt), lb, t)), bt))
  if (!is.null(ly)) h3$secondary <- list(tokenizer_B = h3_run(ly, max(50, NB %/% 4)))
  h3$robustness <- list()
  if (length(not_coded_langs))
    h3$robustness$without_not_coded <- h3_run(drop_langs(lb, not_coded_langs), max(50, NB %/% 4))
  if (length(spec$bp_from_bible_langs))
    h3$robustness$without_bible_byte_premium <- h3_run(drop_langs(lb, spec$bp_from_bible_langs), max(50, NB %/% 4))
  if (length(spec$goldfish_bible_langs) && nrow(drop_langs(lb, spec$goldfish_bible_langs)) >= 15)
    h3$robustness$exploratory_without_goldfish_bible <- tryCatch(
      h3_run(drop_langs(lb, spec$goldfish_bible_langs), max(50, NB %/% 4)), error = function(e) NULL)
  if (length(writing_sens))
    h3$robustness$writing_block <- lapply(writing_sens, function(w) h3_run(lb, max(50, NB %/% 4), modifyList(blocks, list(writing = w))))
  res$H3 <- h3
} else res$H3 <- list(verdict = "not run", reason = "writing block or grammatical blocks missing from the language table")

# ---------------------------------------------------------------- secondary: relative to a compression baseline
# Reviewer C1 (prereg PR 30): H1-H3 refit on log2(neural bits) - log2(n-gram bits) per verse. y_ngram_char
# (character KN 5-gram) is the registered refit; y_ngram (byte 5-gram) is reported but is not script-neutral: in
# multi-byte scripts it sees fewer characters of context, so subtracting it partly removes script effects.
# ---------------------------------------------------------------- exploratory: naturalness adjustment
# Not registered. Goldfish naturalness gap (bits per byte on Bible text minus on web text) entered as a control
# with the Goldfish Bible-exposure indicator and their interaction; then again without the exposed languages.
with_ctrl <- function(extra, expr) {
  old <- ctrl
  ctrl <<- c(ctrl, extra)
  on.exit(ctrl <<- old)
  expr
}
if (!is.null(lb) && "naturalness_gap" %in% names(lb)) {
  keep_nat <- function(d) if (is.null(d)) NULL else droplevels(d[!is.na(d$naturalness_gap), ])
  safe <- function(expr) tryCatch(expr, error = function(e) list(verdict = "not estimable", error = conditionMessage(e)))
  add_exp <- function(d) {
    if (!is.null(d) && !"goldfish_exposure" %in% names(d)) d$goldfish_exposure <- rep(0L, nrow(d))
    d
  }
  nb_ <- add_exp(keep_nat(vb)); ny_ <- add_exp(keep_nat(vy)); nl_ <- add_exp(keep_nat(lb))
  run_set <- function(b, y, l, terms) {
    o <- list(n_langs = nrow(l), controls_added = terms)
    if (!is.null(b) && all(c("SOV", "SVO") %in% b$word_order3)) o$H1 <- safe(h1_test(b, c(writing, terms)))
    if (!is.null(y) && all(c("agglutinative", "fusional") %in% y$morphology)) o$H2 <- safe(with_ctrl(terms, h2_test(y)))
    if ("primary" %in% names(res$H3)) o$H3 <- safe(with_ctrl(terms, h3_run(l, max(50, NB %/% 4))))
    o
  }
  terms_all <- if (length(unique(nl_$goldfish_exposure)) > 1)
    c("naturalness_gap", "goldfish_exposure", "naturalness_gap:goldfish_exposure") else "naturalness_gap"
  ex <- function(d) if (is.null(d)) NULL else droplevels(d[d$goldfish_exposure == 0, ])
  res$exploratory_naturalness <- list(
    note = "exploratory, not registered: Goldfish naturalness gap as a control",
    gap_by_exposure = as.list(tapply(nl_$naturalness_gap, nl_$goldfish_exposure, mean)),
    with_exposure_interaction = run_set(nb_, ny_, nl_, terms_all),
    without_exposed = run_set(ex(nb_), ex(ny_), ex(nl_), "naturalness_gap"))
}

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
  tested <- conf[vapply(rows[conf], function(r) isTRUE(r$converges) && !is.null(r$step2$est), logical(1))]
  # Holm family (prereg section 5 H4; DEVIATIONS 2026-12-21): every registered confirmatory (base, transform) pair,
  # 7 at the tag, whether or not it has run or converged. A member without a step-2 test counts as p = 1, so
  # the correction never shrinks because a transform is missing or failed step 1.
  m_family <- max(length(conf), if (is.null(spec$h4_holm_family_size)) 0 else spec$h4_holm_family_size)
  if (length(tested)) {
    ps <- sapply(rows[tested], function(r) r$step2$p)
    adj <- p.adjust(ps, method = "holm", n = m_family)
    m <- m_family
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
  pass_both <- sum(vapply(rows[conf], function(r) isTRUE(r$speed_effect), logical(1)))
  # "Refuted" needs every registered confirmatory transform to have run and passed step 1.
  all_conv <- n_conf > 0 && n_conf >= m_family &&
    all(vapply(rows[conf], function(r) isTRUE(r$converges), logical(1)))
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
    expl <- as.character(unlist(spec$h4_signed_exploratory))
    for (k in names(signed))
      signed[[k]]$status <- if (k %in% expl) "exploratory (variant below the 70% parser-agreement threshold)" else "confirmatory"
  }
  res$H4 <- list(claim = "At least one information-preserving transform converges within 5% but changes learning speed",
                 data = "Bible counterfactual arm, tokenizer A, each transform vs its parse-and-relinearize identity control",
                 speed_sesoi = paste0("Holm-adjusted CI of the AUC difference entirely beyond +/-", 100 * SPEED_FRAC,
                                      "% of the identity control's mean normalized AUC"),
                 n_confirmatory = n_conf, holm_family_size = m_family, n_pass_both = pass_both, verdict = verdict,
                 transforms = rows,
                 signed = signed)

  # ---------------------------------------------------------------- H2b: Turkish fusionalized vs identity
  hb <- spec$h2b
  h2b_test <- function(d, v = hb$variant) {
    sub <- pair_data(d, hb$base, v)
    if (is.null(sub)) return(NULL)
    m <- fit_lmm("y ~ is_v", RE4, sub)
    c(tost(coef_row(m$fit, "is_v")), model_info(m), list(n_seeds = length(unique(sub$seed))))
  }
  # Registered (DEVIATIONS 2026-12-21, PR 81): tokenizer A (BPE) gives the H2b verdict, bytes are reported beside it,
  # and if the two verdicts differ the result is described as tokenizer-dependent.
  tok_dep <- function(a, b) !is.null(a) && !is.null(b) && !identical(a$verdict, b$verdict)
  if (!is.null(hb)) {
    sy <- cf_all[cf_all$tokenizer == spec$control_tokenizer, ]
    p <- h2b_test(cf)
    if (is.null(p)) res$H2b <- list(verdict = "not run", reason = paste0("no ", hb$base, "-cf-", hb$variant, " and identity runs"))
    else {
      res$H2b <- list(claim = "Fusionalizing Turkish changes final surprisal by less than 5%",
                      data = "Bible counterfactual arm, Turkish fusionalized vs Turkish identity, tokenizer A",
                      primary = p, verdict = p$verdict)
      pb <- if (nrow(sy)) h2b_test(sy) else NULL
      res$H2b$secondary <- list(tokenizer_B = pb)
      res$H2b$tokenizer_dependent <- tok_dep(p, pb)
      if (res$H2b$tokenizer_dependent) res$H2b$description <- "tokenizer-dependent (BPE and byte verdicts differ)"
    }
    # Secondary variant (DEVIATIONS 2026-12-21, R1-2): tur-cf-flexive, tested and reported like the primary.
    for (v2 in as.character(unlist(hb$secondary))) {
      fa <- h2b_test(cf, v2)
      fb <- if (nrow(sy)) h2b_test(sy, v2) else NULL
      row <- if (is.null(fa) && is.null(fb)) list(verdict = "not run", reason = paste0("no ", hb$base, "-cf-", v2, " runs")) else
        list(variant = v2, tokenizer_A = fa, tokenizer_B = fb, verdict = if (is.null(fa)) "not run" else fa$verdict,
             tokenizer_dependent = tok_dep(fa, fb))
      if (is.null(res$H2b$secondary_variants)) res$H2b$secondary_variants <- list()
      res$H2b$secondary_variants[[v2]] <- row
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

# ---------------------------------------------------------------- H1b: English verb-final vs identity across UN sizes
# Registered (prereg section 5 H1b; DEVIATIONS 2026-12-21, PR 91/94): primary variant verb-final English (xov), S-O-V-X
# (sov) secondary. Per size, TOST of variant - identity with (1|document) + (1|seed) + (1|variant:seed); a size with one
# seed takes its contrast from a joint model across sizes that borrows the run-level variance from the multi-seed tiers.
# Supported if all sizes pass TOST (no correction); refuted if at some size, after Holm correction across the sizes,
# the CI excludes 0 and the estimate lies outside +/-SESOI; inconclusive otherwise. Slope over log2(size) descriptive.
h1b_un <- function(un_all, v) {
  dv <- un_all[un_all$variant %in% c(spec$identity, v), ]
  if (!all(c(spec$identity, v) %in% dv$variant)) return(NULL)
  dv$document <- factor(dv$document)
  dv$seed <- factor(dv$seed)
  dv$is_v <- as.numeric(dv$variant == v)
  dv$run <- paste(dv$variant, dv$seed, dv$size_mb)
  dv$seed_size <- paste(dv$seed, dv$size_mb)
  dv$size_f <- factor(dv$size_mb)
  dv$l2size <- log2(dv$size_mb)
  dv
}
run_sd <- function(fit) {
  if (!inherits(fit, "merMod")) return(NA_real_)
  vc <- as.data.frame(VarCorr(fit))
  if (!"run" %in% vc$grp) NA_real_ else vc$sdcor[vc$grp == "run"][1]
}
# Contrast of variant v vs identity at size sz (NULL if either is missing there).
h1b_size <- function(dv, sz) {
  d <- dv[dv$size_mb == sz, ]
  if (!all(c(0, 1) %in% d$is_v)) return(NULL)
  n_seeds <- length(unique(d$seed))
  if (n_seeds >= 2) {
    d$run <- paste(d$is_v, d$seed)
    m <- fit_lmm("y ~ is_v", c(document = "(1|document)", seed = "(1|seed)", run = "(1|run)"), droplevels(d))
    return(c(list(size_mb = sz, n_seeds = n_seeds, provisional = FALSE), tost(coef_row(m$fit, "is_v")), model_info(m),
             list(run_sd = run_sd(m$fit))))
  }
  # One seed at this size (UN 500 MB for now): borrow run-level variance from the multi-seed tiers.
  multi <- tapply(dv$seed, dv$size_mb, function(s) length(unique(s)))
  if (any(multi >= 2, na.rm = TRUE) && length(unique(dv$size_mb)) > 1) {
    m <- fit_lmm("y ~ 0 + size_f + size_f:is_v",
                 c(document = "(1|document)", seed = "(1|seed_size)", run = "(1|run)"), dv)
    return(c(list(size_mb = sz, n_seeds = 1L, provisional = TRUE,
                  note = "one seed at this size: contrast from the joint model across sizes"),
             tost(coef_row(m$fit, paste0("size_f", sz, ":is_v"))), model_info(m), list(run_sd = run_sd(m$fit))))
  }
  m <- fit_lmm("y ~ is_v", c(document = "(1|document)"), droplevels(d))
  c(list(size_mb = sz, n_seeds = 1L, provisional = TRUE,
         note = "one seed and no multi-seed tier: document-level CI only, no seed or run variance"),
    tost(coef_row(m$fit, "is_v")), model_info(m))
}
h1b_slope <- function(dv) {
  # Only sizes where both the variant and the identity control exist: an identity-only size (e.g. UN 500 MB
  # before its variant run finishes) would set the l2size main effect alone and bias the interaction.
  both <- tapply(dv$is_v, dv$size_mb, function(x) all(c(0, 1) %in% x))
  dv <- droplevels(dv[dv$size_mb %in% as.numeric(names(both)[both]), ])
  if (length(unique(dv$size_mb)) < 2) return(NULL)
  ms <- tryCatch(fit_lmm("y ~ is_v * l2size", c(document = "(1|document)", seed = "(1|seed_size)", run = "(1|run)"), dv),
                 error = function(e) NULL)
  if (is.null(ms)) return(list(note = "slope model failed"))
  sl <- coef_row(ms$fit, "is_v:l2size")
  if (!is.null(sl)) sl$ci95 <- sl$est + c(-1, 1) * qt(0.975, sl$df) * sl$se
  c(sl, model_info(ms))
}
# Holm across the sizes for the refutation branch (Holm-compatible CI: k-th smallest p at level 1 - alpha/(m - k + 1)).
h1b_verdict <- function(per) {
  per <- Filter(function(r) !is.null(r$est), per)
  if (!length(per)) return(list(per = per, verdict = "not estimable"))
  ps <- vapply(per, function(r) as.numeric(r$p), numeric(1))
  adj <- p.adjust(ps, method = "holm")
  m <- length(per)
  rk <- rank(ps, ties.method = "first")
  for (k in seq_along(per)) {
    lev <- 0.05 / (m - rk[k] + 1)
    per[[k]]$p_holm <- adj[k]
    per[[k]]$ci_holm <- per[[k]]$est + c(-1, 1) * qt(1 - lev / 2, per[[k]]$df) * per[[k]]$se
    per[[k]]$ci_holm_level <- 1 - lev
    per[[k]]$refutes <- adj[k] < 0.05 && abs(per[[k]]$est) > S
  }
  all_pass <- all(vapply(per, function(r) identical(r$verdict, "supported"), logical(1)))
  any_ref <- any(vapply(per, function(r) isTRUE(r$refutes), logical(1)))
  list(per = per, verdict = if (all_pass) "supported" else if (any_ref) "refuted" else "inconclusive")
}
h1b_variant <- function(un_all, v, sizes) {
  dv <- h1b_un(un_all, v)
  if (is.null(dv)) return(list(variant = v, verdict = "not run", reason = paste0("no UN eng-cf-", v, " and identity runs")))
  per <- Filter(Negate(is.null), lapply(sizes, function(sz) tryCatch(h1b_size(dv, sz), error = function(e) NULL)))
  hv <- h1b_verdict(per)
  rs <- unlist(lapply(hv$per, function(r) r$run_sd))
  list(variant = v, per_size = hv$per, verdict = hv$verdict, slope_per_doubling = h1b_slope(dv),
       sizes_tested = I(vapply(hv$per, function(r) as.numeric(r$size_mb), numeric(1))),
       all_sizes = length(hv$per) == length(sizes),
       provisional = any(vapply(hv$per, function(r) isTRUE(r$provisional), logical(1))),
       realized_run_sd = if (length(rs) && any(is.finite(rs))) max(rs, na.rm = TRUE) else NA_real_)
}
un_all <- read_key("un_cf")
hs <- spec$h1b
h1b_primary <- if (is.null(hs$primary)) "xov" else hs$primary
h1b_secondary <- if (is.null(hs$secondary)) "sov" else as.character(hs$secondary)
if (!is.null(un_all) && spec$identity %in% un_all$variant && any(c(h1b_primary, h1b_secondary) %in% un_all$variant)) {
  sizes <- sort(unique(un_all$size_mb[un_all$variant == spec$identity]))
  pv <- h1b_variant(un_all, h1b_primary, sizes)
  # Support needs all three registered sizes (5, 50, 500 MB) to pass; with a size missing, H1b cannot be supported.
  # The registered sizes come from the spec, not from the data: a size with no runs yet is still missing.
  reg_sizes <- if (is.null(hs$sizes)) c(5, 50, 500) else as.numeric(unlist(hs$sizes))
  pv$sizes_registered <- I(reg_sizes)
  pv$all_sizes <- all(reg_sizes %in% pv$sizes_tested)
  if (identical(pv$verdict, "supported") && !isTRUE(pv$all_sizes)) pv$verdict <- "inconclusive"
  res$H1b <- c(list(claim = "Verb-final English (X-O-V) relinearization costs less than 5% at every UN data size",
                    data = paste("UN arm, English, verb-final (", h1b_primary, ") vs parse-relinearize identity, tokenizer A;",
                                 "Holm across sizes for refutation"),
                    primary_variant = h1b_primary, secondary_variants = I(h1b_secondary)),
               pv[setdiff(names(pv), "variant")])
  res$H1b$secondary <- setNames(lapply(h1b_secondary, function(v) h1b_variant(un_all, v, sizes)), h1b_secondary)
  # Positive control (registered graded dose): local shuffle on a share p of sentences. Sensitivity at a size is shown if
  # some dose has a point estimate between +SESOI and +2*SESOI and a 95% CI excluding 0. At the largest size it is
  # inferred from the smaller sizes unless the p = 0.25 dose runs there.
  doses <- hs$doses
  if (is.null(doses)) doses <- list(localshuffle_p10 = 0.10, localshuffle_p25 = 0.25, localshuffle = 1.0)
  dose_names <- names(doses)
  infer_unless <- if (is.null(hs$dose_at_largest)) "localshuffle_p25" else hs$dose_at_largest
  dose_rows <- lapply(dose_names, function(v) {
    dv <- h1b_un(un_all, v)
    if (is.null(dv)) return(NULL)
    lapply(sizes, function(sz) {
      r <- tryCatch(h1b_size(dv, sz), error = function(e) NULL)
      if (is.null(r) || is.null(r$est)) return(NULL)
      r$variant <- v
      r$p_dose <- doses[[v]]
      r$in_window <- r$est >= S && r$est <= 2 * S
      r$excludes_0 <- r$ci95[1] > 0 || r$ci95[2] < 0
      r$shows_sensitivity <- r$in_window && r$excludes_0
      r
    })
  })
  dose_rows <- Filter(Negate(is.null), unlist(dose_rows, recursive = FALSE))
  pcs <- lapply(sizes, function(sz) {
    rows <- Filter(function(r) r$size_mb == sz, dose_rows)
    direct <- sz != max(sizes) || length(sizes) == 1 ||
      any(vapply(rows, function(r) identical(r$variant, infer_unless), logical(1)))
    shown_direct <- any(vapply(rows, function(r) isTRUE(r$shows_sensitivity), logical(1)))
    list(size_mb = sz, basis = if (direct) "measured" else "inferred from the smaller sizes", doses = rows,
         shown = if (direct) shown_direct else NA)
  })
  for (k in seq_along(pcs)) if (identical(pcs[[k]]$basis, "inferred from the smaller sizes"))
    pcs[[k]]$shown <- length(pcs) > 1 && all(vapply(pcs[-k], function(x) isTRUE(x$shown), logical(1)))
  shown <- vapply(pcs, function(x) isTRUE(x$shown), logical(1))
  full_dose <- dose_names[which.max(unlist(doses))]
  ctrl_dv <- h1b_un(un_all, full_dose)
  res$H1b$positive_control <- list(
    rule = paste("sensitivity at a size: some dose with point estimate in [+SESOI, +2*SESOI] and 95% CI excluding 0;",
                 "at the largest size inferred from the smaller sizes unless", infer_unless, "runs there"),
    doses = doses, per_size = pcs, ran = length(dose_rows) > 0,
    sizes_shown = I(sizes[shown]), pass = length(dose_rows) > 0 && all(shown),
    slope_per_doubling = if (is.null(ctrl_dv)) NULL else c(list(variant = full_dose), h1b_slope(ctrl_dv)))
  res$H1b$informative <- if (length(dose_rows) == 0) NA else all(shown)
  # The slope is read as evidence of growth only if the positive control's cost does not shrink with size.
  csl <- res$H1b$positive_control$slope_per_doubling
  control_shrinks <- !is.null(csl$ci95) && csl$ci95[2] < 0
  res$H1b$control_cost_shrinks <- control_shrinks
  # A refutation is described by the registered slope: only a positive slope matches Arzt et al.
  if (identical(res$H1b$verdict, "refuted")) {
    sl <- res$H1b$slope_per_doubling
    res$H1b$refutation_pattern <- if (is.null(sl$ci95)) "slope not estimable" else
      if (sl$ci95[1] > 0 && !control_shrinks) "cost grows with size (the Arzt et al. pattern)" else
        if (sl$ci95[1] > 0) "positive slope, but the positive control's cost shrinks with size: not read as growth" else
          "flat or negative slope: refutes H1b without supporting the scale claim"
  }
  if (identical(res$H1b$verdict, "supported") && !isTRUE(res$H1b$informative))
    res$H1b$verdict <- "supported (level result of unverified sensitivity)"

  # Parse-noise control (5 and 50 MB): bounds how much of a verb-final effect parser noise could produce.
  pn <- if (is.null(hs$parse_noise)) "parsenoise" else hs$parse_noise
  pdv <- h1b_un(un_all, pn)
  res$H1b$parse_noise <- if (is.null(pdv)) list(verdict = "not run", variant = pn) else
    list(variant = pn, per_size = Filter(Negate(is.null), lapply(sizes, function(sz)
      tryCatch(h1b_size(pdv, sz), error = function(e) NULL))))
  chf <- h1b_un(un_all, "consistent_head_final")
  res$H1b$consistent_head_final <- if (is.null(chf)) list() else
    Filter(Negate(is.null), lapply(sizes, function(sz) tryCatch(h1b_size(chf, sz), error = function(e) NULL)))
} else res$H1b <- list(verdict = "not run", reason = "no UN English identity and verb-final/S-O-V-X runs")

res$seconds <- as.numeric(difftime(Sys.time(), t_start, units = "secs"))
writeLines(toJSON(res, auto_unbox = TRUE, digits = NA, na = "null", null = "null", pretty = TRUE), out_path)
