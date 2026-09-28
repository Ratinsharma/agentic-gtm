"""Static assets for the Objection Copilot pilot UI.

This directory is a real Python package for one packaging reason: ``pip install
agentic-gtm`` has to place ``index.html``, ``app.js``, and ``styles.css`` next to the
installed ``orchestrator`` package, because ``orchestrator/web_app.py`` resolves its
asset root as ``<site-packages>/web``. Declaring the directory as a package lets
``[tool.setuptools.package-data]`` ship the files inside the wheel, so a
non-editable install serves the UI. Nothing in here is importable code.
"""
