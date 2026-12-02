"""LabArchives ELN. Signed REST calls (HMAC-SHA512) returning XML.

You need API credentials from LabArchives (an access key id ``akid`` and its signing ``access_password``),
then either your ``uid`` or your login email plus the "external app" password token from your LabArchives
account settings (used once to look up the uid). Regional servers: set ``url`` (e.g. https://auapi.labarchives.com).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
import xml.etree.ElementTree as ET

from ..sources import register
from . import mock_data as M
from .base import ElnConnector, frame, strip_html
from .http import ElnApiError


def sign(akid: str, password: str, method: str, expires: str) -> str:
    """LabArchives signature: base64(HMAC-SHA512(password, akid + method + expires)), method = last path part."""
    digest = hmac.new(password.encode(), f"{akid}{method}{expires}".encode(), hashlib.sha512).digest()
    return base64.b64encode(digest).decode()


def _xml(text: str) -> ET.Element:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ElnApiError(f"LabArchives returned something that isn't XML: {text[:200]!r}") from e
    err = root.find(".//error")
    if err is not None:
        raise ElnApiError(f"LabArchives error {err.findtext('code')}: {err.findtext('msg')}")
    return root


@register("labarchives")
class LabArchivesConnector(ElnConnector):
    label = "LabArchives"
    secrets = ("akid", "access_password", "uid", "email", "user_token")
    default_url = "https://api.labarchives.com"
    throttle_s = 1.0  # LabArchives asks for at least a second between calls
    setup = {"url": "https://api.labarchives.com", "akid": "env:LABARCHIVES_AKID",
             "access_password": "env:LABARCHIVES_ACCESS_PASSWORD", "uid": "env:LABARCHIVES_UID",
             "notebooks": ["My Notebook"]}
    note = ("entries holds the text of each notebook entry (HTML removed), with its notebook, page and folder "
            "path; attachments are listed by part_type but not downloaded.")

    def _call(self, c, path: str, **params):
        akid = self.secret("akid")
        pw = self.secret("access_password")
        expires = str(int(time.time() * 1000) + 60_000)
        method = path.rsplit("/", 1)[-1]
        q = {**params, "akid": akid, "expires": expires, "sig": sign(akid, pw, method, expires)}
        return _xml(c.get(f"/api/{path}", q).text())

    def _uid(self, c) -> str:
        uid = self.secret("uid", required=False)
        if uid:
            return uid
        email, token = self.secret("email", required=False), self.secret("user_token", required=False)
        if not (email and token):
            raise ValueError(f"source '{self.source.name}': labarchives needs `uid`, or `email` and `user_token`")
        root = self._call(c, "users/user_access_info", login_or_email=email, password=token)
        uid = root.findtext(".//id")
        if not uid:
            raise ElnApiError("LabArchives didn't return a user id")
        return uid

    def fetch(self):
        c = self.client(headers={"Accept": "application/xml"})
        uid = self._uid(c)
        info = self._call(c, "users/user_info_via_id", uid=uid)
        nbs = [{"id": n.findtext("id") or n.findtext("nbid"), "name": n.findtext("name"),
                "is_default": n.findtext("is-default")} for n in info.iter("notebook")]
        wanted = self.opts.get("notebooks")
        if wanted:
            nbs = [n for n in nbs if n["name"] in wanted or n["id"] in map(str, wanted)]
        max_pages = int(self.opts.get("max_pages", 500))
        pages, entries, notes = [], [], []
        for nb in nbs:
            stack = [("0", "")]
            while stack and len(pages) < max_pages:
                parent, prefix = stack.pop()
                level = self._call(c, "tree_tools/get_tree_level", uid=uid, nbid=nb["id"], parent_tree_id=parent)
                for node in level.iter("level-node"):
                    tid, text = node.findtext("tree-id"), node.findtext("display-text") or ""
                    path = f"{prefix}/{text}" if prefix else text
                    if node.findtext("is-page") == "true":
                        pages.append({"notebook": nb["name"], "notebook_id": nb["id"], "page_id": tid,
                                      "page": text, "path": path})
                    else:
                        stack.append((tid, path))
            if len(pages) >= max_pages:
                notes.append(f"stopped at max_pages={max_pages}")
                break
        for pg in pages:
            got = self._call(c, "tree_tools/get_entries_for_page", uid=uid, nbid=pg["notebook_id"],
                             page_tree_id=pg["page_id"], entry_data="true")
            for e in got.iter("entry"):
                entries.append({"notebook": pg["notebook"], "page": pg["page"], "path": pg["path"],
                                "page_id": pg["page_id"], "eid": e.findtext("eid"),
                                "part_type": e.findtext("part-type"), "created_at": e.findtext("created-at"),
                                "updated_at": e.findtext("updated-at"),
                                "text": strip_html(e.findtext("entry-data"))})
        return {"notebooks": frame(nbs, ["id", "name", "is_default"]),
                "pages": frame(pages, ["notebook", "notebook_id", "page_id", "page", "path"]),
                "entries": frame(entries, ["notebook", "page", "path", "page_id", "eid", "part_type",
                                           "created_at", "updated_at", "text"])}, notes

    def mock_handler(self):
        akid = self.secret("akid")
        pw = self.secret("access_password")
        folders = {"f1": ("Cell viability", [e for e in M.EXPERIMENTS if e["category"] == "Cell viability"]),
                   "f2": ("Mechanism", [e for e in M.EXPERIMENTS if e["category"] != "Cell viability"])}

        def node(tid, text, page):
            return (f"<level-node><tree-id>{tid}</tree-id><display-text>{text}</display-text>"
                    f"<is-page type='boolean'>{'true' if page else 'false'}</is-page></level-node>")

        def entry(eid, ptype, created, data):
            from xml.sax.saxutils import escape
            return (f"<entry><eid>{eid}</eid><part-type>{ptype}</part-type><created-at>{created}</created-at>"
                    f"<updated-at>{created}</updated-at><entry-data>{escape(data)}</entry-data></entry>")

        def handler(method, path, q, headers, body):
            m = path.rsplit("/", 1)[-1]
            if q.get("akid") != akid or q.get("sig") != sign(akid, pw, m, q.get("expires", "")):
                return 200, "<error><code>4507</code><msg>Invalid signature</msg></error>"
            if m == "user_access_info":
                return 200, "<users><id>UID123</id><email>ada@example.org</email></users>"
            if m == "user_info_via_id":
                return 200, ("<users><id>UID123</id><notebooks><notebook><id>NB1</id><name>Kinase screen</name>"
                             "<is-default type='boolean'>true</is-default></notebook></notebooks></users>")
            if m == "get_tree_level":
                p = q.get("parent_tree_id")
                if p == "0":
                    body = "".join(node(k, v[0], False) for k, v in folders.items())
                else:
                    body = "".join(node(f"p{e['id']}", e["title"], True) for e in folders[p][1])
                return 200, f"<tree-tools><level-nodes>{body}</level-nodes></tree-tools>"
            if m == "get_entries_for_page":
                e = next(x for x in M.EXPERIMENTS if f"p{x['id']}" == q.get("page_tree_id"))
                summary = (f"Compound: {e['compound']}; Cell line: {e['cell_line']}; IC50 (nM): {e['ic50_nM']}"
                           if e["ic50_nM"] is not None else f"Compound: {e['compound']}")
                body = entry(f"E{e['id']}a", "heading", M.ts(e["date"]), e["title"]) + \
                    entry(f"E{e['id']}b", "text entry", M.ts(e["date"]), e["body"]) + \
                    entry(f"E{e['id']}c", "plain text entry", M.ts(e["date"]), summary)
                return 200, f"<tree-tools><entries>{body}</entries></tree-tools>"
            return 404, "<error><code>404</code><msg>Not found</msg></error>"

        return handler
