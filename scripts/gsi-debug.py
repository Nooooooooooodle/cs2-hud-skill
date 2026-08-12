#!/usr/bin/env python3
"""
GSI snapshot capture — save ONE complete Game State Integration frame to a txt file.

Run it once, let CS2 POST a frame, and it writes the full JSON to a file, then exits.
Use the output file to replay/test your HUD without a live game (curl --data-binary @file).

Usage:
    python gsi-debug.py [port] [output.txt]

    port   defaults to 32121 (matches the standard GSI cfg / HUD server).
           IMPORTANT: only one process can bind a port. If your HUD server is
           running on 32121, stop it first (or pass a different port AND update
           the "uri" in your gamestate_integration_*.cfg to match).
    output defaults to gsi_snapshot.txt

The original naive version read the wrong GSI keys (gamedata['Round']['BombState']).
The real keys are lowercase; bomb state is gamedata['bomb']['state'].
"""

import http.server
import socketserver
import json
import sys
import threading

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 32121
OUTPUT = sys.argv[2] if len(sys.argv) > 2 else 'gsi_snapshot.txt'

# Once this is set, we save the next good frame and shut down.
captured = None


class GSIHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        global captured
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length)
        try:
            gamedata = json.loads(post_data.decode('utf-8'))
        except json.JSONDecodeError:
            self.send_response(200)
            self.end_headers()
            return

        # Prefer a "complete" frame: one that includes the allplayers block.
        # GSI sends partial updates too, so skip those until we see allplayers.
        if captured is None and gamedata.get('allplayers'):
            captured = gamedata

        self.send_response(200)
        self.end_headers()

        if captured is not None:
            # Write the snapshot and shut down the server.
            with open(OUTPUT, 'w', encoding='utf-8') as f:
                json.dump(captured, f, indent=2, ensure_ascii=False)

            n_players = len(captured.get('allplayers', {}))
            map_name = captured.get('map', {}).get('name', '-')
            print(f"Captured one complete frame ({n_players} players, map={map_name})")
            print(f"Saved to: {OUTPUT}")
            threading.Thread(target=self.server.shutdown, daemon=True).start()

    def log_message(self, *args):
        pass  # silence the per-request access logs


if __name__ == '__main__':
    with socketserver.TCPServer(("", PORT), GSIHandler) as httpd:
        print(f"GSI snapshot listener on port {PORT}")
        print(f"Waiting for one frame with allplayers data... (Ctrl+C to abort)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nAborted.")
