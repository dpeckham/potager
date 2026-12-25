The factory now has a `style` agent. Once a week, if a project has no style guide, it proposes one (plus a web page you can print to PDF); if there is one, it only reports where the app's screens stray from it, and the builder follows the guide's rules on screen changes. I tested it with a stand-in for the AI, so no real guide has been written yet.

Choices you might want to change:
- **On by default:** new installs get it switched on, running every seven days.
- **Where reports go:** they are saved in the factory's run history and don't open an issue unless something needs a person.
- **First report:** if the guide already existed, the first one looks at all screen files; later ones look only at what changed.