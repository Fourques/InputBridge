"""Generate a tap cask only for a verified, public, notarized DMG."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request


def cask(version, digest):
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',version) or not re.fullmatch('[a-f0-9]{64}',digest):
        raise ValueError('Expected a stable version and SHA-256')
    return '''cask "inputbridge" do
  version "%s"
  sha256 "%s"

  url "https://github.com/Fourques/InputBridge/releases/download/v#{version}/InputBridge-#{version}-macos-arm64.dmg"
  name "InputBridge"
  desc "Share input and drag files between Mac and Linux X11"
  homepage "https://github.com/Fourques/InputBridge"

  depends_on arch: :arm64

  app "InputBridge.app"
end
''' % (version,digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version')
    parser.add_argument('sha256',help='SHA-256 from the approved release')
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    body = cask(args.version,args.sha256)
    url = re.search(r'url "([^"]+)"',body)[1].replace('#{version}',args.version)
    with tempfile.TemporaryDirectory() as tmp:
        image = Path(tmp)/'InputBridge.dmg'
        digest = hashlib.sha256()
        with urllib.request.urlopen(url,timeout=60) as src, image.open('xb') as dst:
            for chunk in iter(lambda:src.read(1024*1024),b''):
                digest.update(chunk)
                dst.write(chunk)
        if digest.hexdigest()!=args.sha256:
            raise SystemExit('Release checksum mismatch')
        subprocess.run(['hdiutil','verify',image],check=True)
        subprocess.run(['xcrun','stapler','validate',image],check=True)
        subprocess.run(['spctl','--assess','--type','open','--context','context:primary-signature',image],check=True)
        with args.output.open('x',encoding='utf-8') as dest:
            dest.write(body)


if __name__=='__main__':
    main()
