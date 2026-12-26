"""Resolve only configured hard links and mirrored OpenList STRM files."""
from __future__ import annotations

import os
import re
import stat
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote, urlsplit


class SourceError(ValueError):
    """Safe to display. Never include raw STRM URLs or query strings."""


_VIDEO = set(".mkv .mp4 .m4v .avi .mov .flv .wmv .ts .m2ts .webm .mpg .mpeg .rmvb .iso .vob".split())


def _path(raw):
    if (not isinstance(raw, str) or not raw.startswith("/") or raw.startswith("//")
            or "\\" in raw or any(ord(c) < 32 for c in raw)
            or any(part in (".", "..", "") for part in raw.rstrip("/").split("/")[1:])):
        raise SourceError("路径无效，请检查绝对路径和映射")
    return Path(raw)


@contextmanager
def _parent(path):
    # Pin the parent directory for both stat and unlink. Never traverse symlinks.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for name in path.parent.parts[1:]:
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _identity(fd, name, links):
    s = os.stat(name, dir_fd=fd, follow_symlinks=False)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != links or not s.st_ino:
        raise SourceError("文件类型或硬链接数量不符")
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def _check(path, links, writable=True):
    with _parent(path) as fd:
        identity = _identity(fd, path.name, links)
        if writable and not os.access(".", os.W_OK | os.X_OK, dir_fd=fd):
            raise SourceError("来源目录不可写")
        return identity


def _read(path):
    with _parent(path) as fd:
        file = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(file, "rb") as stream:
            data = stream.read(16385)
    if len(data) > 16384:
        raise SourceError("STRM 文件过大")
    url = data.decode("utf-8-sig").strip()
    if len(url.splitlines()) != 1:
        raise SourceError("仅支持单行 STRM")
    return url


def _target(url, prefix):
    base, link = urlsplit(prefix), urlsplit(url)
    if (base.scheme not in ("http", "https") or not base.hostname or base.username is not None
            or base.query or base.fragment or link.fragment
            or (link.scheme, link.netloc) != (base.scheme, base.netloc)):
        raise SourceError("OpenList 地址不匹配")

    def decode(path):
        if re.search(r"%(?![a-fA-F0-9]{2})", path):
            raise SourceError("STRM 编码无效")
        path = unquote(path, errors="strict")
        if re.search(r"%[a-fA-F0-9]{2}", path):
            raise SourceError("STRM 存在重复编码")
        return _path(path.replace("/d//", "/d/", 1) if path.startswith("/d//") else path)

    root, actual = decode(base.path), decode(link.path)
    if (not root.is_relative_to("/d") or len(root.parts) < 3 or not actual.is_relative_to(root)
            or actual.suffix.lower() not in _VIDEO or link.path.endswith("/")):
        raise SourceError("不在 OpenList 视频目录内")
    return actual.relative_to(root)


def _mapping(config, server, path):
    if config["servers"] != [server]:
        raise SourceError("同步删除需只选当前服务器")
    matches = []
    for line in config["source_maps"].splitlines():
        if not line.strip():
            continue
        parts = [_path(s.strip()) for s in line.split("|")]
        if len(parts) not in (2, 3):
            raise SourceError("请检查硬链接映射格式")
        remote, library, source = parts[0], parts[-2], parts[-1]
        if source.is_relative_to(library) or library.is_relative_to(source):
            raise SourceError("资源库与来源目录不能重叠")
        if path.is_relative_to(remote) and path != remote:
            matches.append((library / path.relative_to(remote), source))
    if len(matches) != 1:
        raise SourceError("未匹配唯一硬链接映射")
    return matches[0]


def _raise_io(error):
    raise error


@lru_cache(maxsize=32768)
def _reference(path, prefix, fingerprint):
    # Cache only parsed relative paths, never the signed playback URL. The
    # fingerprint includes ctime, so edits and replacements force a fresh read.
    try:
        return _target(_read(path), prefix)
    except ValueError:
        return None


class Resolver:
    """One download index per root per preview. Only the validated paths are retained."""

    def __init__(self, config):
        self.config = config
        self.indexes = {}
        self.references = {}

    def check_references(self, root, relative):
        if root not in self.references:
            counts = {}
            prefix = self.config["openlist_prefix"]
            with _parent(root / "file"):
                for folder, _, files in os.walk(root, onerror=_raise_io):
                    for name in files:
                        if not name.lower().endswith(".strm"):
                            continue
                        path = Path(folder) / name
                        s = path.lstat()
                        if not stat.S_ISREG(s.st_mode):
                            continue
                        ref = _reference(path, prefix, (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns))
                        if ref:
                            counts[ref] = counts.get(ref, 0) + 1
            self.references[root] = counts
        if self.references[root].get(relative) != 1:
            raise SourceError("网盘源文件未被唯一引用")

    def recheck_references(self, server, path, plan):
        # Run directory traversal before the final playback check, outside the lock.
        if plan and len(plan["files"]) == 2:
            try:
                _, root = _mapping(self.config, server, _path(path))
                relative = Path(plan["files"][0]["path"]).relative_to(self.config["openlist_mount"])
                self.check_references(root, relative)
            except SourceError:
                raise
            except (OSError, ValueError) as exc:
                raise SourceError("无法复核 STRM 生成目录") from exc

    def _index(self, root, strm=False):
        if (root, strm) not in self.indexes:
            index = {}
            with _parent(root / "file"):
                for folder, _, files in os.walk(root, onerror=_raise_io):
                    for name in files:
                        path = Path(folder) / name
                        if path.suffix.lower() not in ({".strm"} if strm else _VIDEO):
                            continue
                        s = path.lstat()
                        if stat.S_ISREG(s.st_mode) and s.st_nlink == 2:
                            index[(s.st_dev, s.st_ino)] = path
            self.indexes[root, strm] = index
        return self.indexes[root, strm]

    def describe(self, server, raw):
        """Read-only inspection. Never return a URL, signed query or deletion plan."""
        locations = []
        try:
            if not isinstance(raw, str) or "?" in raw or "://" in raw:
                raise SourceError("无法展示此媒体地址")
            path = _path(raw)
            strm = path.suffix.lower() == ".strm"
            locations.append(("资源库 STRM" if strm else "资源库视频", str(path)))
            if not self.config.get("source_maps"):
                raise SourceError("请在设置中填写硬链接映射，可保持同步删除关闭")
            if self.config["servers"] != [server]:
                raise SourceError("请在设置中只选择当前服务器以核对映射")
            library, root = _mapping(self.config, server, path)
            if library != path:
                locations.append(("容器内路径", str(library)))
            key = _check(library, 2, writable=False)
            original = self._index(root, strm).get(tuple(key[:2]))
            if (not original or original == library or (original.suffix.lower() == ".strm") != strm
                    or _check(original, 2, writable=False) != key):
                raise SourceError("未找到对应的原始硬链接")
            locations[0] = ("资源库 STRM" if strm else "资源库硬链接", str(path))
            locations.append(("原始 STRM" if strm else "下载源文件", str(original)))
            if strm:
                if not self.config.get("openlist_prefix") or not self.config.get("openlist_mount"):
                    raise SourceError("请配置 OpenList 直链前缀与挂载目录")
                relative = _target(_read(library), self.config["openlist_prefix"])
                video = _path(self.config["openlist_mount"]) / relative
                _check(video, 1, writable=False)
                locations.append(("网盘源视频", str(video)))
            return locations, ""
        except SourceError as exc:
            return locations, str(exc)
        except (OSError, ValueError, TypeError):
            return locations, "无法核实路径，请检查挂载和读取权限"

    def plan(self, server, path, expected=None):
        try:
            library, root = _mapping(self.config, server, _path(path))
            key = _check(library, 2, writable=False)
            files = []
            if library.suffix.lower() == ".strm":
                prefix = self.config["openlist_prefix"]
                if not prefix or not self.config["openlist_mount"]:
                    raise SourceError("请配置 OpenList 直链和挂载目录")
                relative = _target(_read(library), prefix)
                video = _path(self.config["openlist_mount"]) / relative
                # The generator mirrors the original name; MoviePilot may rename the library link.
                original = root / relative.with_suffix(".strm")
                try:
                    original.lstat()
                except FileNotFoundError:
                    original = root / (str(relative) + ".strm")
                if not expected:
                    self.check_references(root, relative)
                files.append({"path": str(video), "id": _check(video, 1)})
            elif library.suffix.lower() in _VIDEO:
                if expected:
                    original = _path(expected["files"][-1]["path"])
                    if not original.is_relative_to(root):
                        raise SourceError("来源目录已变化")
                else:
                    original = self._index(root).get(tuple(key[:2]))
                if not original:
                    raise SourceError("未找到下载目录硬链接")
            else:
                raise SourceError("不支持该文件类型")
            if original == library or _check(original, 2) != key:
                raise SourceError("来源与资源库硬链接不符")
            files.append({"path": str(original), "id": key})
            plan = {"library": str(library), "files": files}
            if expected is not None and expected != plan:
                raise SourceError("源文件已变化")
            return plan
        except SourceError:
            raise
        except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError) as exc:
            raise SourceError("无法核实源文件，请检查挂载、映射和权限") from exc


def paths(plan):
    return [f["path"] for f in plan["files"]] if plan else []


def finish(plan):
    """Run only after confirmed media API success. Removing a link changes ctime."""
    files = plan["files"]
    remaining = paths(plan)
    try:
        library = Path(plan["library"])
        try:
            library.lstat()
        except FileNotFoundError:
            pass
        else:
            raise SourceError("资源库链接仍在")
        if _check(Path(remaining[-1]), 1)[:4] != files[-1]["id"][:4]:
            raise SourceError("下载文件已变化")
        for item in files:
            path = Path(item["path"])
            with _parent(path) as fd:
                current = _identity(fd, path.name, 1)
                if current[:4] != item["id"][:4] or (item is not files[-1] and current != item["id"]):
                    raise SourceError("源文件已变化")
                os.unlink(path.name, dir_fd=fd)
                remaining.pop(0)
    except (OSError, SourceError) as exc:
        reason = str(exc) if isinstance(exc, SourceError) else "文件操作失败"
        return "部分完成", f"服务器已确认删除，{reason}，请核实 " + "、".join(remaining)
    return "已执行", "已同步删除 " + "、".join(paths(plan))
