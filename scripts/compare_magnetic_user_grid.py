"""Compare an M03 result with a user GXF in the same declared physical frame."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'data-pipeline'))
from magnetic_provider_grid import compare_user_gxf  # noqa: E402


def bounded(path,limit):
    with path.open('rb') as stream:
        body=stream.read(limit+1)
    if not body or len(body)>limit:
        raise ValueError('Input is empty or exceeds its byte limit')
    return body


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('result','gxf','output'):
        parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--reference-crs',required=True)
    parser.add_argument('--height-reference',required=True)
    parser.add_argument('--quantity',required=True)
    parser.add_argument('--confirm-nt',action='store_true',required=True)
    args=parser.parse_args()
    try:
        parent=bounded(args.result,256*1048576)
        reference=bounded(args.gxf,32*1048576)
        receipt=compare_user_gxf(json.loads(parent),reference,reference_crs=args.reference_crs,
                                 height_reference=args.height_reference,quantity=args.quantity)
        receipt.update(schema='magnetic-user-grid-comparison-1',
            parentResultSha256=hashlib.sha256(parent).hexdigest(),
            gridSha256=hashlib.sha256(reference).hexdigest(),
            crs=args.reference_crs,heightReference=args.height_reference,quantity=args.quantity,
            method='local minus bilinear provider; no datum transformation')
        with args.output.open('x',encoding='utf-8',newline='\n') as stream:
            json.dump(receipt,stream,allow_nan=False)
            stream.write('\n')
    except (OSError,ValueError,KeyError,TypeError) as error:
        parser.exit(2,f'Comparison failed: {error}\n')


if __name__=='__main__':
    main()
