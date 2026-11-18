#!/usr/bin/env python3
"""Website R16: crawlable EN/AR navigation, preserving R15 content and controls."""
import importlib.util
from pathlib import Path

PARENT_IMAGE = 'sha256:cd41c6fa588bb2b169032146bb4d4cc047df94e04f2c3976119dd927dee6b714'


def configure():
    spec = importlib.util.spec_from_file_location('jakh_website_r16_parent', Path(__file__).with_name('website_release_r15.py'))
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    engine = parent.configure()
    engine.RELEASE = 'jakh-website-20261118-r16'
    engine.RELEASE_FOLDER = 'website-20261118-r16'
    engine.WEBSITE_TAG = 'jakh-website:20261118-r16'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r16'
    engine.MANIFEST = 'deploy/release/website-r16.json'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    original_manifest, original_checks = engine.make_manifest, engine.site_checks
    original_facts = engine.stage_facts

    def make_manifest(checkout):
        result = original_manifest(checkout)
        for locale in ('en', 'ar'):
            for key in ('platform', 'solutions', 'implementation', 'resources'):
                result['expect_text'][f'/{locale}/?r16={key}'] = f'class="nav-dropdown" id="nav-{key}" hidden=""'
        return result

    def site_checks(get, manifest, assets):
        result = original_checks(get, manifest, assets)
        # Check every delivered page, not just the homepages or the source JSX.
        for path in manifest['pages']:
            status, body = get(path)
            for key in ('platform', 'solutions', 'implementation', 'resources'):
                if status != 200 or f'class="nav-dropdown" id="nav-{key}" hidden=""' not in body:
                    result['failures'].append(f'{path}: missing collapsed {key} navigation')
        return result

    def facts(args):
        engine.require(engine.inspect(engine.WEBSITE)['Image'] == PARENT_IMAGE,
                       'R16 requires the accepted R15 website image; inspect any newer release before proceeding')
        return original_facts(args)

    engine.make_manifest, engine.site_checks = make_manifest, site_checks
    engine.stage_facts = facts
    engine.VM_STAGES['facts'] = facts
    return engine


if __name__ == '__main__':
    configure().main()
