"""Native Explorer file drops without an external Tk dependency."""
import ctypes as c


def install(root, receive):
    shell = c.windll.shell32
    common = c.windll.comctl32
    ptr = c.c_void_p
    uint = c.c_uint
    signature = c.WINFUNCTYPE(c.c_ssize_t, ptr, uint, ptr, ptr, ptr, ptr)
    common.DefSubclassProc.argtypes = (ptr, uint, ptr, ptr)
    common.DefSubclassProc.restype = c.c_ssize_t
    common.SetWindowSubclass.argtypes = (ptr, ptr, ptr, ptr)
    common.RemoveWindowSubclass.argtypes = (ptr, ptr, ptr)
    shell.DragQueryFileW.argtypes = (ptr, uint, c.c_wchar_p, uint)
    shell.DragAcceptFiles.argtypes = (ptr, c.c_int)
    shell.DragFinish.argtypes = (ptr,)
    hwnd = int(root.frame(), 0)

    @signature
    def handle(window, message, wparam, lparam, identifier, reference):
        if message != 0x233:
            return common.DefSubclassProc(window, message, wparam, lparam)
        try:
            paths = []
            for index in range(min(9, shell.DragQueryFileW(wparam, 0xffffffff, None, 0))):
                buf = c.create_unicode_buffer(shell.DragQueryFileW(wparam, index, None, 0) + 1)
                shell.DragQueryFileW(wparam, index, buf, len(buf))
                paths.append(buf.value)
            if paths:
                root.after_idle(receive, paths)
        finally:
            shell.DragFinish(wparam)
        return 0

    if not common.SetWindowSubclass(hwnd, handle, 1, 0):
        return lambda: None
    shell.DragAcceptFiles(hwnd, True)

    def remove():
        shell.DragAcceptFiles(hwnd, False)
        common.RemoveWindowSubclass(hwnd, handle, 1)
    return remove
