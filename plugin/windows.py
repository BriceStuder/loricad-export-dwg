"""Ce qui est demandé à Windows, avec la seule bibliothèque standard : la boîte
« Enregistrer sous », le presse-papiers et la langue. Ailleurs que sous Windows
chaque fonction dit qu'elle ne sait pas faire, et le parcours s'en passe."""

import ctypes
import os
import subprocess
import sys

SOUS_WINDOWS = sys.platform == "win32"

if SOUS_WINDOWS:
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def options_sans_console():
    """Pour ``subprocess`` : aucune fenêtre de console n'apparaît."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if SOUS_WINDOWS else {}


def langue():
    """La langue d'affichage de Windows (« fr »...), ou celle du système ailleurs."""
    if SOUS_WINDOWS:
        nombre, taille = wintypes.ULONG(), wintypes.ULONG()
        lire = _kernel32.GetUserPreferredUILanguages
        if lire(8, ctypes.byref(nombre), None, ctypes.byref(taille)) and taille.value:
            tampon = ctypes.create_unicode_buffer(taille.value)
            if lire(8, ctypes.byref(nombre), tampon, ctypes.byref(taille)):
                return tampon.value[:2].lower()
        return "en"
    return (os.environ.get("LC_ALL") or os.environ.get("LANG") or "en")[:2].lower()


def fenetre_de(pid):
    """La fenêtre principale du programme ``pid`` (LoriCAD), ou ``None``."""
    if not SOUS_WINDOWS:
        return None
    trouvees = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.GetWindow.restype = wintypes.HWND
    _user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]

    def voir(hwnd, _):
        proprietaire = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(proprietaire))
        if proprietaire.value == pid and _user32.IsWindowVisible(wintypes.HWND(hwnd)):
            cadre = wintypes.RECT()
            _user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(cadre))
            aire = max(0, cadre.right - cadre.left) * max(0, cadre.bottom - cadre.top)
            if aire and not _user32.GetWindow(hwnd, 4):  # 4 : GW_OWNER
                trouvees.append((aire, hwnd))
        return True

    _user32.EnumWindows(proto(voir), 0)
    return max(trouvees)[1] if trouvees else None


def demande_fichier(titre, filtre, dossier, nom, proprietaire=None):
    """La boîte « Enregistrer sous » de Windows. Le chemin choisi, ou ``None``
    si l'utilisateur annule ; elle demande elle-même avant de remplacer un
    fichier. ``OSError`` si elle n'a pas pu s'ouvrir."""
    if not SOUS_WINDOWS:
        raise OSError("pas de boîte Windows sur ce système")

    class Demande(ctypes.Structure):
        _fields_ = [
            ("lStructSize", wintypes.DWORD),
            ("hwndOwner", wintypes.HWND),
            ("hInstance", wintypes.HINSTANCE),
            ("lpstrFilter", wintypes.LPCWSTR),
            ("lpstrCustomFilter", wintypes.LPWSTR),
            ("nMaxCustFilter", wintypes.DWORD),
            ("nFilterIndex", wintypes.DWORD),
            ("lpstrFile", ctypes.c_void_p),
            ("nMaxFile", wintypes.DWORD),
            ("lpstrFileTitle", wintypes.LPWSTR),
            ("nMaxFileTitle", wintypes.DWORD),
            ("lpstrInitialDir", wintypes.LPCWSTR),
            ("lpstrTitle", wintypes.LPCWSTR),
            ("Flags", wintypes.DWORD),
            ("nFileOffset", wintypes.WORD),
            ("nFileExtension", wintypes.WORD),
            ("lpstrDefExt", wintypes.LPCWSTR),
            ("lCustData", wintypes.LPARAM),
            ("lpfnHook", ctypes.c_void_p),
            ("lpTemplateName", wintypes.LPCWSTR),
            ("pvReserved", ctypes.c_void_p),
            ("dwReserved", wintypes.DWORD),
            ("FlagsEx", wintypes.DWORD),
        ]

    comdlg32 = ctypes.WinDLL("comdlg32", use_last_error=True)
    ole32 = ctypes.WinDLL("ole32")
    tampon = ctypes.create_unicode_buffer(32768)
    tampon.value = nom
    demande = Demande()
    demande.lStructSize = ctypes.sizeof(Demande)
    demande.hwndOwner = proprietaire
    demande.lpstrFilter = f"{filtre}\0*.dwg\0"
    demande.nFilterIndex = 1
    demande.lpstrFile = ctypes.cast(tampon, ctypes.c_void_p)
    demande.nMaxFile = len(tampon)
    demande.lpstrInitialDir = dossier or None
    demande.lpstrTitle = titre
    demande.lpstrDefExt = "dwg"
    # Question avant de remplacer, dossier existant, pas de fichier protégé,
    # dossier courant gardé, rien dans les documents récents.
    demande.Flags = 0x2 | 0x4 | 0x8 | 0x800 | 0x8000 | 0x80000 | 0x800000 | 0x2000000
    # Nette sur un écran agrandi : python.exe ne le demande pas de lui-même.
    nettete = None
    try:
        _user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        _user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        nettete = _user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except AttributeError:
        pass  # Windows antérieur à 2016
    ole32.OleInitialize(None)
    try:
        if comdlg32.GetSaveFileNameW(ctypes.byref(demande)):
            return tampon.value
        erreur = comdlg32.CommDlgExtendedError()
        if erreur:
            raise OSError(f"la boîte de Windows a échoué (0x{erreur:04X})")
        return None
    finally:
        ole32.OleUninitialize()
        if nettete:
            _user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(nettete))


def copie_texte(texte):
    """Met ``texte`` dans le presse-papiers ; dit si c'est fait."""
    if not SOUS_WINDOWS:
        return False
    _kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    _kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    _kernel32.GlobalLock.restype = ctypes.c_void_p
    _kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    _kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    _kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    _user32.SetClipboardData.restype = wintypes.HANDLE
    _user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    donnees = texte.encode("utf-16-le") + b"\0\0"
    bloc = _kernel32.GlobalAlloc(0x2, len(donnees))
    if not bloc:
        return False
    place = _kernel32.GlobalLock(bloc)
    ctypes.memmove(place, donnees, len(donnees))
    _kernel32.GlobalUnlock(bloc)
    if not _user32.OpenClipboard(None):
        _kernel32.GlobalFree(bloc)
        return False
    try:
        _user32.EmptyClipboard()
        # 13 : CF_UNICODETEXT. Windows devient propriétaire du bloc.
        fait = bool(_user32.SetClipboardData(13, bloc))
    finally:
        _user32.CloseClipboard()
    if not fait:
        _kernel32.GlobalFree(bloc)
    return fait
