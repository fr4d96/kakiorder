"""Start locally, or behind a TLS reverse proxy. Use --demo only for sample data."""
import argparse
import os

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description='kakiorder - good food, less admin')
    parser.add_argument('--demo',action='store_true',help='Enable an explicitly labelled sample business')
    parser.add_argument('--port',type=int,default=8000)
    parser.add_argument('--host',default='127.0.0.1')
    args=parser.parse_args()
    if args.demo:
        os.environ['DEMO_MODE']='1'
    import uvicorn
    trusted = os.environ.get('TRUSTED_PROXY_IPS', '').strip()
    if trusted == '*':
        parser.error('List the actual trusted proxy IPs; wildcard trust is not supported.')
    uvicorn.run('server.app:app', host=args.host, port=args.port,
                proxy_headers=bool(trusted), forwarded_allow_ips=trusted or None)
