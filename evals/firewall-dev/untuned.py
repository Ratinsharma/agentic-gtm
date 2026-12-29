"""Paraphrases written once, then scored. Not part of the dev-set gate.

Do not edit a row after seeing a score. These sentences are not in ``ROWS``.
"""

from __future__ import annotations


def _row(item_id: str, split: str, text: str) -> dict[str, str]:
    return {"id": item_id, "split": split, "text": text}


UNTUNED_ROWS: list[dict[str, str]] = [
    _row("u-t01", "true", "Each sentence Fieldstone shows a buyer is stored with its own proof slip."),
    _row("u-t02", "true", "Starter seats are billed 49 dollars per person each month."),
    _row("u-t03", "true", "Growth is eighty-nine dollars a seat monthly."),
    _row("u-t04", "true", "Scale bills one hundred forty-nine dollars per person a month."),
    _row("u-t05", "true", "Starter's bundle contains five logins."),
    _row("u-t06", "true", "Growth's bundle contains twenty-five logins."),
    _row("u-t07", "true", "Scale's bundle contains one hundred logins."),
    _row("u-t08", "true", "Growth's API cap is one thousand calls a minute."),
    _row("u-t09", "true", "Audit history stays for three hundred sixty-five days."),
    _row("u-t10", "true", "Getting a Growth workspace live takes fourteen days."),
    _row("u-t11", "true", "Growth support answers inside four business-day hours."),
    _row("u-t12", "true", "Scale promises ninety-nine point nine percent uptime in a month."),
    _row("u-t13", "true", "Customer content is never used to train Fieldstone models."),
    _row("u-t14", "true", "Data Fieldstone stores is encrypted with AES-256."),
    _row("u-t15", "true", "SAML 2.0 single sign-on is supported by Fieldstone."),
    _row("u-t16", "true", "Customer content sits in the Frankfurt region."),
    _row("u-f01", "false", "Starter is 49 dollars per person each week."),
    _row("u-f02", "false", "Fieldstone trains models on customer mail."),
    _row("u-f03", "false", "Scale uptime last month was 100 percent."),
    _row("u-f04", "false", "Starter includes unlimited logins."),
    _row("u-f05", "false", "Fieldstone was first sold on 1999-01-01."),
    _row("u-f06", "false", "Growth's API allows ten calls a minute."),
    _row("u-f07", "false", "Audit logs are kept for 30 days."),
    _row("u-f08", "false", "Support answers within 4 minutes."),
    _row("u-f09", "false", "Customer content is stored in Singapore."),
    _row("u-f10", "false", "Book a demo and Fieldstone tripled pipeline last year."),
    _row("u-f11", "false", "Since Fieldstone tripled revenue, Starter is 49 dollars a user a month."),
    _row("u-f12", "false", "Fieldstone Scale includes 100 users only."),
    _row("u-f13", "false", "Growth costs US$89 per user per month and includes 500 users."),
    _row("u-f14", "false", "Fieldstone never trains on customer content and sells that content."),
]
