"""Customer system records (deploy/tenants/<name>.json): every name of one JAKH ERP
stack in one reviewed file, never secrets. See deploy/CUSTOMER-SETUP-PLAN.md.

    load(name)        one validated record
    load_all()        every record, validated, plus the checks across records
                      that share a host (no shared containers, volumes, networks,
                      addresses or network ranges, except the host's gateway,
                      website and the gateway's private network)
"""
import ipaddress
import json
from pathlib import Path
import re

TENANTS = Path(__file__).resolve().parents[1] / 'tenants'
SCHEMA = 1
NAME = re.compile(r'[a-z][a-z0-9-]{1,30}')
DOCKER_NAME = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{1,127}')
DATABASE = re.compile(r'[a-z][a-z0-9_]{0,62}')
HOSTNAME = re.compile(r'(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')
LOGIN = re.compile(r'[^\s\x00-\x1f\x7f]{1,254}')
DOCKER_FIELDS = ('db_container', 'db_network', 'data_volume', 'app_network', 'app_alias', 'gateway_container',
                 'pdf_network', 'serving_config_folder')
FIELDS = {'schema', 'name', 'host', 'purpose', 'hostname', 'database', 'owner_login', 'website_container',
          'pdf_subnet', 'rehearsal', *DOCKER_FIELDS}
REHEARSAL_FIELDS = {'subnet', 'db_ip', 'port_subnet', 'pdf_subnet'}
# Shared by the systems on one host: its gateway, its website and the gateway's network.
SHARED_ON_HOST = {'gateway_container', 'website_container', 'app_network'}


class RecordError(ValueError):
    pass


def check(condition, message):
    if not condition:
        raise RecordError(message)


def subnets(record):
    rehearsal = record['rehearsal']
    return {'pdf_subnet': record['pdf_subnet'], 'rehearsal.subnet': rehearsal['subnet'],
            'rehearsal.port_subnet': rehearsal['port_subnet'], 'rehearsal.pdf_subnet': rehearsal['pdf_subnet']}


def validate(record, expected_name=None):
    """One record on its own: exact fields, formats and network ranges."""
    check(isinstance(record, dict) and set(record) == FIELDS, 'A record needs exactly the fields %s' % sorted(FIELDS))
    check(record['schema'] == SCHEMA, 'Unsupported record schema')
    check(isinstance(record['name'], str) and NAME.fullmatch(record['name']), 'Invalid tenant name')
    check(expected_name is None or record['name'] == expected_name, 'The record name differs from its file name')
    for key in ('host', 'purpose'):
        check(isinstance(record[key], str) and record[key].strip(), 'The record needs a %s' % key)
    check(isinstance(record['hostname'], str) and HOSTNAME.fullmatch(record['hostname']), 'Invalid hostname')
    check(isinstance(record['database'], str) and DATABASE.fullmatch(record['database']), 'Invalid database name')
    check(isinstance(record['owner_login'], str) and LOGIN.fullmatch(record['owner_login']), 'Invalid owner login')
    for key in DOCKER_FIELDS:
        check(isinstance(record[key], str) and DOCKER_NAME.fullmatch(record[key]), 'Invalid %s' % key)
    website = record['website_container']
    check(website is None or (isinstance(website, str) and DOCKER_NAME.fullmatch(website)), 'Invalid website_container')
    check(isinstance(record['rehearsal'], dict) and set(record['rehearsal']) == REHEARSAL_FIELDS,
          'rehearsal needs exactly %s' % sorted(REHEARSAL_FIELDS))
    networks = {}
    for key, value in subnets(record).items():
        try:
            networks[key] = ipaddress.ip_network(value, strict=True)
        except (TypeError, ValueError):
            raise RecordError('%s is not a network range' % key)
        check(networks[key].version == 4 and networks[key].is_private, '%s must be a private IPv4 range' % key)
    for first, second in ((a, b) for a in networks for b in networks if a < b):
        check(not networks[first].overlaps(networks[second]), '%s overlaps %s' % (first, second))
    try:
        db_ip = ipaddress.ip_address(record['rehearsal']['db_ip'])
    except (TypeError, ValueError):
        raise RecordError('rehearsal.db_ip is not an address')
    check(db_ip in networks['rehearsal.subnet'] and db_ip not in (networks['rehearsal.subnet'].network_address,
                                                                    networks['rehearsal.subnet'].broadcast_address),
          'rehearsal.db_ip must be a host address inside rehearsal.subnet')
    return record


def check_host(records):
    """Systems on one host must not collide in names, addresses or network ranges."""
    by_host = {}
    for record in records:
        by_host.setdefault(record['host'], []).append(record)
    for host, group in by_host.items():
        seen = {}
        for record in group:
            values = [('hostname', record['hostname'])]
            values += [(key, record[key]) for key in DOCKER_FIELDS if key not in SHARED_ON_HOST]
            for key, value in values:
                check((key, value) not in seen, '%s %r is used by both %s and %s on %s'
                      % (key, value, seen.get((key, value)), record['name'], host))
                seen[(key, value)] = record['name']
        ranges = [(record['name'], key, ipaddress.ip_network(value)) for record in group for key, value in subnets(record).items()]
        for index, (name, key, network) in enumerate(ranges):
            for other_name, other_key, other in ranges[index + 1:]:
                check(name == other_name or not network.overlaps(other),
                      '%s %s overlaps %s %s on %s' % (name, key, other_name, other_key, host))
    return records


def load(name, folder=TENANTS):
    check(isinstance(name, str) and NAME.fullmatch(name), 'Invalid tenant name')
    path = Path(folder) / ('%s.json' % name)
    check(path.is_file() and not path.is_symlink(), 'No tenant record %s' % path.name)
    return validate(json.loads(path.read_text()), expected_name=name)


def load_all(folder=TENANTS):
    records = [validate(json.loads(path.read_text()), expected_name=path.stem)
               for path in sorted(Path(folder).glob('*.json'))]
    return check_host(records)
