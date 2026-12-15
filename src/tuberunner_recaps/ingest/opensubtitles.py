"""Search and download film subtitles from OpenSubtitles (REST API v1, api.opensubtitles.com).

Search and download film subtitles via OpenSubtitles. Pass `--video` with the local film file
whenever you can: the tool hashes it and OpenSubtitles marks subtitles made for that exact release
(`moviehash_match`), which need no time shift. Without a hash match, check the result's fps against
the film's and line it up before using its timestamps.

Usage (from the repo root; the script reads plain environment variables, so pass --env-file):
    uv run --env-file .env recap subtitles search "Inception" --year 2010 --video D:/Movies/film.mkv
    uv run --env-file .env recap subtitles download "Inception" --year 2010 \
        --video D:/Movies/film.mkv --out projects/<name>/media/transcript.srt

`download` takes the top-ranked result unless `--pick N` (a rank from `search`) or `--file-id` is given.
It writes the .srt as UTF-8 plus `<out>.json` with where it came from (release, fps, hash match,
file id) for the project BRIEF. It never overwrites an existing file without `--force`.

Environment:
    OPENSUBTITLES_API_KEY    required
    OPENSUBTITLES_USERNAME   optional; with the password, logs in to lift the anonymous daily
    OPENSUBTITLES_PASSWORD   download limit
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

API_BASE = "https://api.opensubtitles.com/api/v1"
USER_AGENT = "tuberunner-movie-recaps v0.1"
HASH_CHUNK = 65536  # OpenSubtitles hash: file size + 64-bit word sum of the first and last 64 KiB

# transport(method, url, headers, body_bytes_or_None) -> (status, response_bytes)
Transport = Callable[[str, str, dict[str, str], bytes | None], tuple[int, bytes]]


class OpenSubtitlesError(RuntimeError):
    pass


def urllib_transport(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def movie_hash(path: Path) -> str:
    """OpenSubtitles movie hash (16 hex chars) of a local video file."""
    size = path.stat().st_size
    if size < HASH_CHUNK * 2:
        raise OpenSubtitlesError(f"{path} is too small to hash ({size} bytes)")
    total = size
    with path.open("rb") as fh:
        for offset in (0, size - HASH_CHUNK):
            fh.seek(offset)
            chunk = fh.read(HASH_CHUNK)
            for (word,) in struct.iter_unpack("<Q", chunk):
                total = (total + word) & 0xFFFFFFFFFFFFFFFF
    return f"{total:016x}"


def search_params(
    query: str | None,
    *,
    year: int | None = None,
    imdb_id: str | None = None,
    moviehash: str | None = None,
    languages: str = "en",
) -> dict[str, str]:
    """Query parameters. The API wants lowercase values in alphabetical key order (else it redirects)."""
    params: dict[str, str] = {"languages": languages.lower(), "type": "movie"}
    if imdb_id:
        params["imdb_id"] = str(int(imdb_id.lower().removeprefix("tt")))
    elif query:
        params["query"] = query.lower()
    if year and not imdb_id:
        params["year"] = str(year)
    if moviehash:
        params["moviehash"] = moviehash.lower()
    if not (imdb_id or query or moviehash):
        raise OpenSubtitlesError("give a title, --imdb or --video")
    return dict(sorted(params.items()))


@dataclass
class Candidate:
    file_id: int
    file_name: str
    release: str
    language: str
    fps: float | None
    hearing_impaired: bool
    machine_or_ai: bool
    from_trusted: bool
    moviehash_match: bool
    download_count: int
    files_in_set: int
    title: str
    year: int | None
    imdb_id: int | None
    url: str

    def summary(self) -> dict[str, Any]:
        return self.__dict__.copy()


def parse_candidates(payload: dict[str, Any]) -> list[Candidate]:
    out: list[Candidate] = []
    for item in payload.get("data", []):
        a = item.get("attributes", {})
        files = a.get("files") or []
        if not files:
            continue
        feat = a.get("feature_details") or {}
        first = min(files, key=lambda f: f.get("cd_number") or 1)
        out.append(Candidate(
            file_id=int(first["file_id"]),
            file_name=first.get("file_name") or "",
            release=a.get("release") or "",
            language=a.get("language") or "",
            fps=float(a["fps"]) if a.get("fps") else None,
            hearing_impaired=bool(a.get("hearing_impaired")),
            machine_or_ai=bool(a.get("machine_translated") or a.get("ai_translated")),
            from_trusted=bool(a.get("from_trusted")),
            moviehash_match=bool(a.get("moviehash_match")),
            download_count=int(a.get("download_count") or 0),
            files_in_set=len(files),
            title=feat.get("title") or feat.get("movie_name") or "",
            year=feat.get("year"),
            imdb_id=feat.get("imdb_id"),
            url=a.get("url") or "",
        ))
    return out


def one_film(cands: list[Candidate], year: int | None = None) -> tuple[list[Candidate], int]:
    """Title searches also return other films; keep the one meant (year match, then most results).

    Returns the kept candidates and how many were dropped.
    """
    if not cands:
        return cands, 0
    pool = [c for c in cands if year and c.year == year] or cands
    counts: dict[Any, int] = {}
    for c in pool:
        counts[c.imdb_id] = counts.get(c.imdb_id, 0) + 1
    film = max(counts, key=lambda k: (k is not None, counts[k]))
    kept = [c for c in cands if c.imdb_id == film]
    return kept, len(cands) - len(kept)


def rank(cands: list[Candidate], *, prefer_hi: bool = False) -> list[Candidate]:
    """Best first: exact release hash, human-made, one file, trusted uploader, HI preference, popularity."""
    def key(c: Candidate) -> tuple:
        return (
            not c.moviehash_match,
            c.machine_or_ai,
            c.files_in_set != 1,
            not c.from_trusted,
            c.hearing_impaired != prefer_hi,
            -c.download_count,
        )
    return sorted(cands, key=key)


def decode_srt(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - cp1252 decodes nearly anything
        text = raw.decode("latin-1")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def count_cues(text: str) -> int:
    return sum(1 for line in text.split("\n") if "-->" in line)


class Client:
    def __init__(self, api_key: str, transport: Transport = urllib_transport, base: str = API_BASE):
        if not api_key:
            raise OpenSubtitlesError("OPENSUBTITLES_API_KEY is not set (run with: uv run --env-file .env ...)")
        self.api_key = api_key
        self.transport = transport
        self.base = base
        self.token: str | None = None

    def _headers(self) -> dict[str, str]:
        h = {
            "Api-Key": self.api_key,
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _call(self, method: str, path: str, *, params: dict[str, str] | None = None, body: dict | None = None) -> dict:
        url = f"{self.base}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        status, raw = self.transport(method, url, self._headers(), data)
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            payload = {"message": raw[:200].decode("utf-8", "replace")}
        if status >= 400:
            msg = payload.get("message") or payload.get("errors") or payload
            raise OpenSubtitlesError(f"{method} {path} failed (HTTP {status}): {msg}")
        return payload

    def login(self, username: str, password: str) -> None:
        payload = self._call("POST", "/login", body={"username": username, "password": password})
        self.token = payload.get("token")
        base_url = payload.get("base_url")
        if base_url:
            self.base = f"https://{base_url.removeprefix('https://').rstrip('/')}/api/v1"

    def search(self, params: dict[str, str]) -> list[Candidate]:
        return parse_candidates(self._call("GET", "/subtitles", params=params))

    def download(self, file_id: int) -> tuple[bytes, dict[str, Any]]:
        info = self._call("POST", "/download", body={"file_id": file_id})
        link = info.get("link")
        if not link:
            raise OpenSubtitlesError(f"no download link returned: {info.get('message') or info}")
        status, raw = self.transport("GET", link, {"User-Agent": USER_AGENT}, None)
        if status >= 400:
            raise OpenSubtitlesError(f"subtitle file download failed (HTTP {status})")
        return raw, info


def client_from_env(transport: Transport = urllib_transport) -> Client:
    client = Client(os.environ.get("OPENSUBTITLES_API_KEY", ""), transport)
    user, pw = os.environ.get("OPENSUBTITLES_USERNAME"), os.environ.get("OPENSUBTITLES_PASSWORD")
    if user and pw:
        client.login(user, pw)
    return client


def find(client: Client, args: argparse.Namespace) -> tuple[list[Candidate], str | None]:
    mhash = movie_hash(Path(args.video)) if args.video else None
    params = search_params(args.title, year=args.year, imdb_id=args.imdb, moviehash=mhash, languages=args.lang)
    cands, dropped = one_film(client.search(params), args.year)
    if dropped:
        print(f"(left out {dropped} result(s) for other films; pass --imdb to choose the film yourself)")
    return rank(cands, prefer_hi=args.hi), mhash


def print_table(cands: list[Candidate], limit: int) -> None:
    if not cands:
        print("No subtitles found.")
        return
    print(f"{'#':>2}  {'hash':4}  {'fps':>6}  {'HI':2}  {'dl':>7}  release")
    for i, c in enumerate(cands[:limit], 1):
        flags = ("yes " if c.moviehash_match else "    ")
        hi = "HI" if c.hearing_impaired else "  "
        fps = f"{c.fps:.3f}" if c.fps else "   ?  "
        note = "  [machine/AI]" if c.machine_or_ai else ""
        note += f"  [{c.files_in_set} files]" if c.files_in_set != 1 else ""
        print(f"{i:>2}  {flags}  {fps:>6}  {hi}  {c.download_count:>7}  {c.release or c.file_name}{note}")
    print(f"\n{len(cands)} result(s). Film: {cands[0].title} ({cands[0].year}), imdb {cands[0].imdb_id}")


def cmd_search(args: argparse.Namespace, client: Client) -> int:
    cands, mhash = find(client, args)
    if mhash:
        print(f"movie hash {mhash}")
    print_table(cands, args.limit)
    return 0


def cmd_download(args: argparse.Namespace, client: Client) -> int:
    out = Path(args.out)
    meta_path = out.with_name(out.name + ".json")
    if out.exists() and not args.force:
        raise OpenSubtitlesError(f"{out} already exists; pass --force to overwrite")

    chosen: Candidate | None = None
    mhash = None
    if args.file_id:
        file_id = args.file_id
    else:
        cands, mhash = find(client, args)
        if not cands:
            raise OpenSubtitlesError("no subtitles found")
        if not 1 <= args.pick <= len(cands):
            raise OpenSubtitlesError(f"--pick {args.pick} is out of range (1..{len(cands)})")
        chosen = cands[args.pick - 1]
        file_id = chosen.file_id

    raw, info = client.download(file_id)
    text = decode_srt(raw)
    cues = count_cues(text)
    if cues == 0:
        raise OpenSubtitlesError("downloaded file has no subtitle cues; nothing written")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")

    meta = {
        "source": "opensubtitles",
        "file_id": file_id,
        "file_name": info.get("file_name"),
        "cues": cues,
        "video": str(args.video) if args.video else None,
        "movie_hash": mhash,
        "candidate": chosen.summary() if chosen else None,
        "downloads_remaining": info.get("remaining"),
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"wrote {out} ({cues} cues) and {meta_path.name}")
    if chosen:
        print(f"release: {chosen.release or chosen.file_name}  fps: {chosen.fps or '?'}  HI: {chosen.hearing_impaired}")
        if args.video and not chosen.moviehash_match:
            print("WARNING: not a hash match for this video file; check fps and sync before using its timestamps.")
        elif not args.video:
            print("NOTE: no --video given, so the release match is unverified; check sync before using its timestamps.")
    if info.get("remaining") is not None:
        print(f"downloads left today: {info['remaining']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("search", "download"):
        s = sub.add_parser(name)
        s.add_argument("title", nargs="?", help="film title (not needed with --imdb)")
        s.add_argument("--year", type=int)
        s.add_argument("--imdb", help="IMDb id, e.g. tt1675434 (more precise than the title)")
        s.add_argument("--video", help="local film file; its hash finds subtitles made for this release")
        s.add_argument("--lang", default="en", help="language code(s), comma-separated (default en)")
        s.add_argument("--hi", action="store_true", help="prefer hearing-impaired (SDH) subtitles")
        if name == "search":
            s.add_argument("--limit", type=int, default=15)
        else:
            s.add_argument("--out", required=True, help="where to write the .srt")
            s.add_argument("--pick", type=int, default=1, help="rank from `search` to download (default 1)")
            s.add_argument("--file-id", type=int, help="download this OpenSubtitles file id directly")
            s.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    return p


def main(argv: list[str] | None = None, transport: Transport = urllib_transport) -> int:
    args = build_parser().parse_args(argv)
    try:
        client = client_from_env(transport)
        return {"search": cmd_search, "download": cmd_download}[args.command](args, client)
    except OpenSubtitlesError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
