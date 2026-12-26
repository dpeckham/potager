# The guide incorrectly says Windows is supported (#78)

docs/style-guide/BRAND_AND_STYLE_GUIDE.md line 180 describes the factory as a terminal program for Mac, Linux and Windows. INSTALL.md line 90 explicitly says Windows is not supported yet. The platform review misrepresents where the product runs.



Found in the review of #76, which was merged as 9487ac75ead1425620794b4ee7e611aca31c81bb. That was for #76, style: I wrote the style guide in docs/style-guide and committed it; the product itself is unchanged:

> I wrote the style guide in `docs/style-guide` and committed it; the product itself is unchanged.
> 
> It comes with short rules for coding agents, the design values in a file, and a script that builds a preview page. The script runs and the fast tests pass. There was no browser here, so I haven't seen the preview or the dashboard on screen, and there's no picture.
> 
> You'll have a written description of how the factory looks and talks today, plus a list of things to fix. The main ones are that the dashboard loses a keyboard user's place when it redraws or reloads, its button outlines are very faint, and its text ignores the browser's font size setting. I assumed the plain look with no logo is intentional, and that the pictures in the `design` folder are old sketches rather than the brand.

## The factory said

The style guide and its preview page now say the terminal program runs on Mac and Linux, and that Windows isn't supported yet. The fast tests pass, and I committed the change without pushing it.

I kept the comparison with Microsoft's design guidelines (the "Fluent (Windows)" column), because it judges how the design measures up and doesn't claim the factory runs on Windows.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 60b35bb997e6f72d02e69c8b780101bafac43eb2.

---

The pull request for it:

# The guide incorrectly says Windows is supported (#79)

The style guide and its preview page now say the terminal program runs on Mac and Linux, and that Windows isn't supported yet. The fast tests pass, and I committed the change without pushing it.

I kept the comparison with Microsoft's design guidelines (the "Fluent (Windows)" column), because it judges how the design measures up and doesn't claim the factory runs on Windows.

Closes #78.

## The factory said

Every check passed.