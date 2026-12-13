"""Local-only evidence viewer with no control routes."""
import os
import secrets
import socket
import sys
import threading
import webbrowser
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn
from onecontrol.core.household import Household

WEB=Path(__file__).resolve().parents[1]/"web"


def create_lab(path,token):
    app=FastAPI(openapi_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost"])

    @app.get("/")
    def home():
        return FileResponse(WEB/"lab.html")

    @app.get("/home.css")
    def css():
        return FileResponse(WEB/"home.css")

    @app.get("/lab.js")
    def js():
        return FileResponse(WEB/"lab.js",media_type="application/javascript")

    @app.get("/snapshot")
    def snapshot(request:Request):
        headers={"Cache-Control":"no-store"}
        if not secrets.compare_digest(request.headers.get("authorization","").encode(),("Bearer "+token).encode()):
            return JSONResponse({"status":"denied"},403,headers=headers)
        try:
            if path.stat().st_size>131072:
                raise ValueError()
            data=Household.model_validate_json(path.read_text(encoding="utf-8-sig")).report()
        except (OSError,ValueError,TypeError):
            return JSONResponse({"status":"invalid snapshot"},422,headers=headers)
        return JSONResponse(data,headers=headers)
    return app


if __name__=="__main__":
    if not sys.stdout.isatty():
        sys.exit("Use a private local terminal")
    path=Path(os.environ["LOCALAPPDATA"])/"HDM-Lab"/"household-lab.json"
    if not path.is_file():
        sys.exit("Missing local household-lab.json. See README.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        token=secrets.token_urlsafe(24)
        url=f"http://127.0.0.1:{sock.getsockname()[1]}/"
        print("Local viewer",url,"Temporary code:",token,flush=True)
        threading.Timer(1,webbrowser.open,args=(url,)).start()
        uvicorn.Server(uvicorn.Config(create_lab(path,token),access_log=False,proxy_headers=False)).run(sockets=[sock])
