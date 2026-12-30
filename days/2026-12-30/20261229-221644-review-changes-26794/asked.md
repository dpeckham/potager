# Performance of webapp (#135)

The loading of the webapp is very slow. Improve the load time.

## The factory said

The change is committed; I'm leaving the before-and-after picture as an SVG, since turning it into a PNG didn't work here.

The dashboard now loads much faster. In a simulated busy month, the first load after it starts went from about 21 seconds to under 4, and later loads from about 7.5 seconds to 3. These aren't timings from your own project, so your numbers will differ. It should also be quicker when you open it from another computer.

I assumed one small trade-off is fine: if a change is merged just as the page is loading, its review status, and so the release advice, can be slightly off until the next refresh, about 30 seconds later.

The picture is in `.git/show/dashboard-load-time-before-and-after.svg`.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 9714345584332e35de4d3eb9a259d0ce54284f86.

---

The pull request for it:

# Performance of webapp (#136)

The change is committed; I'm leaving the before-and-after picture as an SVG, since turning it into a PNG didn't work here.

The dashboard now loads much faster. In a simulated busy month, the first load after it starts went from about 21 seconds to under 4, and later loads from about 7.5 seconds to 3. These aren't timings from your own project, so your numbers will differ. It should also be quicker when you open it from another computer.

I assumed one small trade-off is fine: if a change is merged just as the page is loading, its review status, and so the release advice, can be slightly off until the next refresh, about 30 seconds later.

The picture is in `.git/show/dashboard-load-time-before-and-after.svg`.

Closes #135.