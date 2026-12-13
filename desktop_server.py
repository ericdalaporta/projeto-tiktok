import os,threading,sys
os.environ.update(HOST='127.0.0.1',PORT='8787')
with open('desktop-server.log','w',encoding='utf-8',buffering=1) as log:
    sys.stdout=sys.stderr=log
    try:
        import uvicorn,app
        server=uvicorn.Server(uvicorn.Config(app.app,host='127.0.0.1',port=8787,log_level='warning'))
        def monitor():
            sys.stdin.readline()
            server.should_exit=True
        threading.Thread(target=monitor,daemon=True).start()
        server.run()
    except Exception:
        import traceback
        traceback.print_exc()
