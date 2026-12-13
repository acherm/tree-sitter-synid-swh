mean_sd <- function(x) {
  c(mean = mean(x), sd = sd(x))
}

values <- c(1, 2, 3, 4)
print(mean_sd(values))
