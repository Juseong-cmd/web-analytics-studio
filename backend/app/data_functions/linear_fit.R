# Fit an ordinary least squares line and return complete pairs in input order.
data <- read.csv("input.csv", colClasses = c("numeric", "numeric"),
                 na.strings = "__WAS_NULL__", check.names = FALSE)
data <- data[complete.cases(data), , drop = FALSE]
if (nrow(data) < 2L || length(unique(data$x)) < 2L) {
    stop("The predictor needs at least two distinct values")
}
fit <- stats::lm(y ~ x, data = data)
data$fitted <- stats::fitted(fit)
data$residual <- stats::residuals(fit)
write.csv(data, "output.csv", row.names = FALSE, na = "__WAS_NULL__")
