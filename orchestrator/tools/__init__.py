"""Async tool functions for scout agents (GitHub, arXiv live; others stubbed)."""
from .web import arxiv_search, blog_rss, github_search, producthunt_search

__all__ = ["arxiv_search", "blog_rss", "github_search", "producthunt_search"]
