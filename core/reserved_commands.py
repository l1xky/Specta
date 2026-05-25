"""Bot command names that must not be used as checker triggers."""
RESERVED_COMMANDS = frozenset({
    "start", "help", "menu", "credits", "buy", "admin",
    "profile", "add", "manage",
    "bin", "proxy", "fake", "gen",
    "addproxy", "addproxies", "removeproxy", "proxylist", "testproxy",
    "checkproxies", "clearproxies", "myproxy",
    "getemojiids", "set", "addpremium", "removepremium", "premiumlist",
    "ban", "unban", "stats", "clearreports",
    "panel", "addcommand", "broadcast", "gates",
    "addcredits", "removecredits", "setcredits", "users", "reloadcmds",
    "setdisplay", "settrigger",
})
