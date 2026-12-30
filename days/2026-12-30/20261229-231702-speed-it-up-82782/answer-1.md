I changed nothing: I found no speed-up big enough to be worth making.

- **What got bigger:** the factory's own code grew, mostly from new features such as the warning about missing GitHub permissions. I saw no worthwhile way to shrink it without taking out things people asked for.
- **Speed:** a simple command takes about 0.15 to 0.17 seconds. It could be about 0.06 seconds quicker, but you wouldn't notice that, and it would leave temporary files in the product's folder.
- **Tests:** the quick tests all passed in about 12 seconds.