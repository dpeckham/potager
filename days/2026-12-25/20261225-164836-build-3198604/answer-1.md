The fix is committed and the tests pass, so I'm writing up the short summary now.

Pull requests that only delete the style guide, design tokens or a stylesheet now get a style review instead of passing automatically. The reviewer is told to send the change back unless something replaces what was removed or nothing needs it any more.

I assumed you wouldn't want every such deletion blocked outright, since clearing out an unused stylesheet is legitimate. This also means deleting other interface files covered by the style check now triggers a review.