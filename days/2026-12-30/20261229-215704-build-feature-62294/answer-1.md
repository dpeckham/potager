The change is committed; I'm leaving the before-and-after picture as an SVG, since turning it into a PNG didn't work here.

The dashboard now loads much faster. In a simulated busy month, the first load after it starts went from about 21 seconds to under 4, and later loads from about 7.5 seconds to 3. These aren't timings from your own project, so your numbers will differ. It should also be quicker when you open it from another computer.

I assumed one small trade-off is fine: if a change is merged just as the page is loading, its review status, and so the release advice, can be slightly off until the next refresh, about 30 seconds later.

The picture is in `.git/show/dashboard-load-time-before-and-after.svg`.