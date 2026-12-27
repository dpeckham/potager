"""The web server under the factory's own pages: the dashboard, and the page that makes the apps."""
from http.server import ThreadingHTTPServer
import sys


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # A browser that left, as when a tab is closed. Only the browser's connection ends like this here: GitHub being away is a Refused or a Stuck.
        if not isinstance(sys.exception(), (BrokenPipeError, ConnectionResetError)):
            super().handle_error(request, client_address)
