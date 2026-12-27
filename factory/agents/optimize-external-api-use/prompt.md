Make sure this product calls external APIs no more than it needs to, so that nobody gets a surprise bill or hits a rate limit once many people use it.
Find every place that calls one, and ask how often it runs when there are a thousand times more users or items. Look for:
- a call in a loop, or one for each item, where one call could get them all
- the same thing asked for again, where the answer could be kept or shared
- a call that gets more than is used, where a narrower one, fewer fields or a cheaper one gives the same result
- polling, retries and refreshes with no limit, or that don't wait longer each time
- calls that start again with every keystroke, redraw or page view

Repair the ones that could grow the most first. What people see has to stay the same, and nothing may become older than they would accept. Show the difference with a test that counts the calls, against a stand-in: never call the real API to try it out.
Say for each repair how many calls it took before and how many now. If only a limit or an alert at the provider can prevent a spike, ask a person to set it.
