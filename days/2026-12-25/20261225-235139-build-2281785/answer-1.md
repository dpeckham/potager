When a change to the factory lands, the running factory now finishes the work it has in progress, then restarts itself and the dashboard on the new version. **You'll need to restart it by hand one last time**, because the copy running now doesn't know how to do this yet.

I made two choices you might want otherwise:
- **Waiting:** nothing new starts while it waits, including **Run now** requests, and the dashboard updates only at the restart. A long job can therefore delay both.
- **Broken updates:** if the new version can't start at all, the factory keeps running the old one and notes this in its output.