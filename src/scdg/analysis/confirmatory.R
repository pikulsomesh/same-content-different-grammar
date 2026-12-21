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
       boot_failed = sum(is.na(boot)), lofo_range = range(lofo, na.rm = TRUE), lofo_flagged = flagged)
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
    without_not_coded = if (length(not_coded_langs)) h1_test(drop_langs(vb, not_coded_langs)) else NULL)
  res$H1 <- h1
} else res$H1 <- list(verdict = "not run", reason = "no Bible bpe data with SOV and SVO languages")

# ---------------------------------------------------------------- H2: agglutinative vs fusional, tokenizer B
h2_test <- function(d) {
  m <- fit_lmm(paste("y ~", rhs(c("morphology", writing))), RE_VERSE, d)
  c(tost(coef_row(m$fit, "morphologyagglutinative")), model_info(m))
}
if (!is.null(vy) && all(c("agglutinative", "fusional") %in% vy$morphology)) {
  h2 <- list(claim = "Agglutinative and fusional languages differ by less than 5% with byte-level input",
             data = "Bible arm, tokenizer B (bytes), final checkpoint; adjusted for the writing-system block",
             primary = h2_test(vy))
  h2$verdict <- h2$primary$verdict
  h2$secondary <- list()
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
    # Robustness check 5 (prereg PR 30): without the low-confidence morphological-type codings.
    without_low_confidence_morphology = if (length(spec$morph_low_confidence_langs))
      h2_test(drop_langs(vy, spec$morph_low_confidence_langs)) else NULL)
  res$H2 <- h2
} else res$H2 <- list(verdict = "not run", reason = "no Bible byte data with agglutinative and fusional languages")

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
h3_gains <- function(d) {
  n <- nrow(d)
  fit <- function(terms) lang_fit(paste("y ~", rhs(terms)), d)
  r0 <- r2m_adj(fit(character(0)), n)
  g <- sapply(names(blocks)[lengths(blocks) > 0], function(b) r2m_adj(fit(blocks[[b]]), n) - r0)
  g
}
h3_D <- function(g) unname(g["writing"] - max(g[names(g) != "writing"]))
h3_run <- function(d, nb) {
  g <- h3_gains(d)
  boot <- replicate(nb, tryCatch(h3_D(h3_gains(family_boot(d))), error = function(e) NA_real_))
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
  res$H3 <- h3
} else res$H3 <- list(verdict = "not run", reason = "writing block or grammatical blocks missing from the language table")

# ---------------------------------------------------------------- H4: counterfactual speed vs convergence
cf <- read_key("cf_verses")
cfr <- read_key("cf_runs")
if (!is.null(cf)) {
  cf <- cf[cf$tokenizer == spec$primary_tokenizer, ]
  cf$verse <- factor(cf$verse)
  cf$seed <- factor(cf$seed)
  rows <- list()
  for (b in sort(unique(cf$base))) {
    idn <- cf[cf$base == b & cf$variant == spec$identity, ]
    if (nrow(idn) == 0) next
    for (v in setdiff(sort(unique(cf$variant[cf$base == b])), spec$identity)) {
      sub <- rbind(idn, cf[cf$base == b & cf$variant == v, ])
      sub$is_v <- as.numeric(sub$variant == v)
      sub$run <- paste(sub$variant, sub$seed)
      # (1|variant:seed) keeps verses from acting as independent replicates of one run (prereg PR 30).
      RE4 <- c(verse = "(1|verse)", seed = "(1|seed)", run = "(1|run)")
      m1 <- fit_lmm("y ~ is_v", RE4, sub)
      s1 <- tost(coef_row(m1$fit, "is_v"))
      cls <- spec$transforms[[paste0(b, "/", v)]]
      row <- list(base = b, variant = v, class = if (is.null(cls)) "exploratory (unregistered)" else cls,
                  step1 = c(s1, model_info(m1)), converges = identical(s1$verdict, "supported"))
      if (all(is.finite(sub$auc))) {
        m2 <- fit_lmm("auc ~ is_v", RE4, sub)
        row$step2 <- c(coef_row(m2$fit, "is_v"), model_info(m2), list(level = "verse"))
      } else if (!is.null(cfr)) {
        rr <- cfr[cfr$tokenizer == spec$primary_tokenizer & cfr$base == b & cfr$variant %in% c(v, spec$identity), ]
        rr$is_v <- as.numeric(rr$variant == v)
        row$step2 <- c(coef_row(lm(auc_norm ~ is_v, rr), "is_v"),
                       list(level = "run (per-verse curves not logged)"))
      }
      rows[[length(rows) + 1]] <- row
    }
  }
  conf <- which(sapply(rows, function(r) r$class == "confirmatory"))
  tested <- conf[sapply(rows[conf], function(r) r$converges && !is.null(r$step2))]
  if (length(tested)) {
    adj <- p.adjust(sapply(rows[tested], function(r) r$step2$p), method = "holm")
    for (k in seq_along(tested)) rows[[tested[k]]]$step2$p_holm <- adj[k]
  }
  for (k in seq_along(rows)) {
    r <- rows[[k]]
    rows[[k]]$speed_effect <- !is.null(r$step2) && !is.null(r$step2$p_holm) && r$step2$p_holm < 0.05
  }
  n_conf <- length(conf)
  pass_both <- sum(sapply(rows[conf], function(r) isTRUE(r$speed_effect)))
  all_conv <- n_conf > 0 && all(sapply(rows[conf], function(r) r$converges))
  verdict <- if (pass_both > 0) "supported" else if (all_conv) "refuted" else "inconclusive"
  res$H4 <- list(claim = "At least one information-preserving transform converges within 5% but changes learning speed",
                 data = "Bible counterfactual arm, tokenizer A, each transform vs its parse-and-relinearize identity control",
                 n_confirmatory = n_conf, n_pass_both = pass_both, verdict = verdict, transforms = rows)
} else res$H4 <- list(verdict = "not run", reason = "no counterfactual runs with an identity control")

# ---------------------------------------------------------------- coding sensitivity (prereg section 7)
recode <- function(d, cs) {
  if (is.null(d)) return(NULL)
  hit <- d$lang %in% cs$langs
  if (cs$column == "family") {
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
un <- read_key("un_cf")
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
} else res$H1b <- list(verdict = "not run", reason = "no UN English identity/sov runs")

res$seconds <- as.numeric(difftime(Sys.time(), t_start, units = "secs"))
writeLines(toJSON(res, auto_unbox = TRUE, digits = NA, na = "null", null = "null", pretty = TRUE), out_path)
