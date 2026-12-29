"""Approved-claim packs shipped beside the orchestrator package.

``load_pack`` reads ``<root>/packs/<name>``. In a checkout, root is the
repository. In a wheel, root is ``site-packages``, so these files have to
be package data.
"""
