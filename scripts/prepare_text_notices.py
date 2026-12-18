"""Copy the local converter's license into the portable package."""
from importlib.metadata import distribution
from pathlib import Path


def main():
    package = Path(__file__).resolve().parent.parent/'dist/GroqAudio-v0.2-beta/third-party'
    package.mkdir(parents=True,exist_ok=True)
    dist = distribution('opencc-python-reimplemented')
    licenses = [f for f in dist.files if Path(str(f)).name.upper().startswith(('LICENSE','NOTICE','COPYING'))]
    if not licenses:
        raise RuntimeError('OpenCC license not found')
    for source in licenses:
        (package/('OpenCC-'+Path(str(source)).name)).write_bytes(dist.locate_file(source).read_bytes())


if __name__ == '__main__':
    main()
