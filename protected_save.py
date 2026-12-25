"""Windows-only protected snapshot. Working SQLite files exist in a temporary directory while open."""
import ctypes
from ctypes import wintypes as win
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile
import zipfile

HEADER=b"HuiSheng-Windows-v1\0"
MAX_BYTES=32*1024*1024
FILES=("events.sqlite","day1.sqlite","day7.sqlite","day30.sqlite","rehearsal.json")
FIRST=tuple("first/"+n for n in FILES)


class Blob(ctypes.Structure):
    _fields_=[("cbData",win.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]


def windows(data,*,unlock=False):
    if os.name!="nt":
        raise RuntimeError("保护存档需要 Windows 当前登录用户。没有切换为明文存档。")
    crypto=ctypes.WinDLL("crypt32",use_last_error=True)
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    operation=crypto.CryptUnprotectData if unlock else crypto.CryptProtectData
    operation.restype=win.BOOL
    operation.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.POINTER(Blob),ctypes.c_void_p,
                        ctypes.c_void_p,win.DWORD,ctypes.POINTER(Blob)]
    kernel.LocalFree.argtypes=[ctypes.c_void_p]
    kernel.LocalFree.restype=ctypes.c_void_p
    buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
    source,out=Blob(len(data),buf),Blob()
    try:
        if not operation(ctypes.byref(source),None,None,None,None,1,ctypes.byref(out)):
            raise RuntimeError("Windows 无法处理保护存档，请检查登录用户和文件完整性。")
        return ctypes.string_at(out.pbData,out.cbData)
    finally:
        ctypes.memset(buf,0,len(data))
        if out.pbData:
            ctypes.memset(out.pbData,0,out.cbData)
            kernel.LocalFree(out.pbData)


class ProtectedSave:
    def __init__(self,root,filename):
        if os.name!="nt":
            raise RuntimeError("保护存档需要 Windows。")
        import msvcrt
        p=Path(filename)
        if p.suffix.casefold()!=".hsv" or p.is_symlink() or (p.exists() and not p.is_file()):
            raise ValueError("请选择独立的 .hsv 文件。")
        self.path=p.resolve()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.working=None
        self.handle=None
        try:
            lock=self.path.with_suffix(".hsv.lock")
            if lock.is_symlink():raise RuntimeError("存档锁文件异常。")
            self.handle=lock.open("a+b")
            self.handle.seek(0)
            try:msvcrt.locking(self.handle.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:raise RuntimeError("另一窗口正在使用该存档，请先关闭它。") from None
            self.working=TemporaryDirectory(prefix="local-",dir=root)
            self.folder=Path(self.working.name)
            if self.path.exists():self.restore()
        except BaseException:
            self.close()
            raise

    def restore(self):
        if self.path.stat().st_size>MAX_BYTES:
            raise ValueError("文件过大，未打开。")
        raw=self.path.read_bytes()
        if not raw.startswith(HEADER):
            raise ValueError("并非可用的洄声保护存档，未覆盖该文件。")
        plain=windows(raw[len(HEADER):],unlock=True)
        try:
            with zipfile.ZipFile(BytesIO(plain)) as z:
                names=z.namelist()
                if (len(set(names))!=len(names) or set(names) not in (set(FILES),set(FILES+FIRST))
                        or sum(i.file_size for i in z.infolist())>MAX_BYTES):
                    raise ValueError("存档结构或容量异常，已停止恢复。")
                for name in names:
                    dest=self.folder/name
                    dest.parent.mkdir(exist_ok=True)
                    dest.write_bytes(z.read(name))
        except (zipfile.BadZipFile,KeyError,RuntimeError):
            raise ValueError("存档已损坏，未覆盖原文件。") from None

    def checkpoint(self):
        names=FILES+(FIRST if (self.folder/"first").is_dir() else ())
        buf=BytesIO()
        try:
            if sum((self.folder/name).stat().st_size for name in names)>MAX_BYTES:
                raise RuntimeError("存档超出 32 MiB 限制，不能保存。")
            with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED) as z:
                for name in names:
                    source=self.folder/name
                    if source.is_symlink() or any(Path(str(source)+s).exists() for s in ("-wal","-journal")):
                        raise RuntimeError("本机记录正在变动，暂时不能保存。")
                    z.write(source,arcname=name)
            protected=HEADER+windows(buf.getvalue())
            if len(protected)>MAX_BYTES:raise RuntimeError("保护存档已超出限制。")
            if windows(protected[len(HEADER):],unlock=True)!=buf.getvalue():
                raise RuntimeError("存档回读核对失败，已保留旧文件。")
            with NamedTemporaryFile(dir=self.path.parent,prefix=".hs-",suffix=".pending",delete=False) as f:
                temp=Path(f.name)
                try:
                    f.write(protected)
                    f.flush()
                    os.fsync(f.fileno())
                except BaseException:
                    f.close()
                    temp.unlink(missing_ok=True)
                    raise
            try:os.replace(temp,self.path)
            finally:temp.unlink(missing_ok=True)
        except OSError:
            raise RuntimeError("未能保存最新修改，已保留旧存档。请检查磁盘空间和写入权限后重试。") from None

    def close(self):
        try:
            if self.working:self.working.cleanup()
        finally:
            self.working=None
            if self.handle:self.handle.close()
            self.handle=None
