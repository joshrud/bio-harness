Put extra root certificates here (PEM files ending in `.crt`) before `docker build` if your network
inspects TLS (common on corporate and hospital networks). They are added to the image's trust store,
which pip, Python and opencode all use. Leave the folder empty otherwise.
