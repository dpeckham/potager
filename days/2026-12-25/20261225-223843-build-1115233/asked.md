# Remove CSS and literal scanning from the style agent (#36)

The style agent should not need to know anything about CSS or scan for color and font literals.

- When run for the first time (no style guide exists yet), it should create a style guide based on whatever is in the repository.
- On subsequent runs (and pull request reviews), it should simply evaluate the changed code directly against the style guide.

Trying to parse CSS and match raw color/font literals in the pre-scan led to a chain of regex edge cases (#15, #19, #20, #23) that aren't worth maintaining when the agent itself already evaluates the code against the guide. We turned down fixing further CSS parsing edge cases (#23, closed as won't fix) or adding a CSS parser—keep the style agent simple.