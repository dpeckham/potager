The style agent no longer searches your files for colours or fonts typed in by hand. With no style guide it writes one from whatever is in the repository, and after that it just reads the changes and judges them against the guide.

Choices you might want to change:
- **More pull request checks:** if you set it to check pull requests, it now reviews every one once a guide exists, including ones that don't touch the look of the product, so it may cost more.
- **Old settings:** the options for allowing a hand-typed value and for limiting which files it checks are gone. Any exception you want should now be written into the guide.
- **New guides and contrast:** new guides no longer include a stylesheet file of the colours and fonts. The agent still checks that text is readable against its background.