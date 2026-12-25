I've fixed the problem and committed it. I'm now writing up the summary.

The factory will no longer delete files in an existing project's `asked` folder when it restarts, or fail to start because that folder contains a subfolder. Builds with access to that folder can also no longer create or remove **Run now** requests. A **Run now** click still waiting at the moment the factory updates to this fix may be dropped, so press it again if that happens.

The fast tests and the related slow tests passed, except one about builds keeping their own folder, which was skipped because this environment can't run it.