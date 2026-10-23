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
DOCKER_FIELDS = ('db_container', 'db_network', 'data_volume', 'pg_volume', 'app_network', 'app_alias',
                 'gateway_container', 'pdf_network', 'serving_config_folder')
# Set when tenant.py creates the system; an adopted (pre-existing) system may leave them null.
SETUP_FIELDS = ('db_role', 'company_name', 'support_login')
FIELDS = {'schema', 'name', 'host', 'purpose', 'adopted', 'hostname', 'aliases', 'database', 'owner_login', 'website_container',
          'website_enquiries', 'db_subnet', 'db_ip', 'country', 'currency', 'localization', 'pdf_subnet', 'rehearsal', *DOCKER_FIELDS, *SETUP_FIELDS}
CURRENCY = re.compile(r'[A-Z]{3}')
COUNTRY = re.compile(r'[A-Z]{2}')
MODULE = re.compile(r'[a-z][a-z0-9_]{1,62}')
EMAIL = re.compile(r'[^@\s]{1,64}@[a-z0-9.-]{3,190}\.[a-z]{2,63}')
REHEARSAL_FIELDS = {'subnet', 'db_ip', 'port_subnet', 'pdf_subnet'}
# A new system's owner may sign in with the address the host's website delivers its enquiries
# to (ENQUIRY_RECIPIENT in the website's private configuration). tenant.py reads it on the
# server, so it is never in Git, receipts or output.
WEBSITE_RECIPIENT = 'website:enquiry-recipient'
# Names and addresses JAKH itself uses: JAKH CRM (its backups are under crm/ in the bucket), the
# customer portal my.jakh.net and the email-reply domain. ops.jakh.net joins them once the ops
# record is removed (deploy/CRM-RUNBOOK.md step 6).
RESERVED_NAMES = {'crm', 'my', 'reply', 'www', 'api', 'mail'}
RESERVED_HOSTNAMES = {'%s.jakh.net' % name for name in RESERVED_NAMES}
# Shared by the systems on one host: its gateway, its website and the gateway's network.
SHARED_ON_HOST = {'gateway_container', 'website_container', 'app_network'}


class RecordError(ValueError):
    pass


def check(condition, message):
    if not condition:
        raise RecordError(message)


def subnets(record):
    rehearsal = record['rehearsal']
    return {'db_subnet': record['db_subnet'], 'pdf_subnet': record['pdf_subnet'], 'rehearsal.subnet': rehearsal['subnet'],
            'rehearsal.port_subnet': rehearsal['port_subnet'], 'rehearsal.pdf_subnet': rehearsal['pdf_subnet']}


def validate(record, expected_name=None):
    """One record on its own: exact fields, formats and network ranges."""
    check(isinstance(record, dict) and set(record) == FIELDS, 'A record needs exactly the fields %s' % sorted(FIELDS))
    check(record['schema'] == SCHEMA, 'Unsupported record schema')
    check(isinstance(record['name'], str) and NAME.fullmatch(record['name']), 'Invalid tenant name')
    check(record['name'] not in RESERVED_NAMES, 'The name %s is one JAKH itself uses' % record['name'])
    check(expected_name is None or record['name'] == expected_name, 'The record name differs from its file name')
    for key in ('host', 'purpose'):
        check(isinstance(record[key], str) and record[key].strip(), 'The record needs a %s' % key)
    check(isinstance(record['adopted'], bool), 'adopted must be true or false')
    adopted = record['adopted']
    role = record['db_role']
    check((adopted and role is None) or (isinstance(role, str) and DATABASE.fullmatch(role)
                                         and role not in ('postgres', 'jakh_cluster_admin')), 'Invalid db_role')
    company = record['company_name']
    check((adopted and company is None) or (isinstance(company, str) and company.strip() and len(company) <= 120
                                            and not any(ord(c) < 32 for c in company)), 'Invalid company_name')
    support = record['support_login']
    check(support is None or (isinstance(support, str) and EMAIL.fullmatch(support)), 'Invalid support_login')
    owner = record['owner_login']
    check(adopted or (isinstance(owner, str) and (EMAIL.fullmatch(owner) or (owner == WEBSITE_RECIPIENT
                                                                             and record['website_container']))),
          'A new system needs the owner email as owner_login (or %s on a host with the website)' % WEBSITE_RECIPIENT)
    check((adopted and record['currency'] is None) or (isinstance(record['currency'], str) and CURRENCY.fullmatch(record['currency'])),
          'Invalid currency')
    check((adopted and record['country'] is None) or (isinstance(record['country'], str) and COUNTRY.fullmatch(record['country'])),
          'Invalid country')
    check(record['localization'] is None or (isinstance(record['localization'], str) and MODULE.fullmatch(record['localization'])),
          'Invalid localization module')
    check(isinstance(record['hostname'], str) and HOSTNAME.fullmatch(record['hostname']), 'Invalid hostname')
    # Extra addresses of the same system (gateway_config.py serves them like its own address).
    aliases = record['aliases']
    check(isinstance(aliases, list) and all(isinstance(alias, str) and HOSTNAME.fullmatch(alias) for alias in aliases)
          and len(set(aliases)) == len(aliases) and record['hostname'] not in aliases, 'Invalid aliases')
    check(not ({record['hostname'], *aliases} & RESERVED_HOSTNAMES), 'That address is one JAKH itself uses')
    check(isinstance(record['database'], str) and DATABASE.fullmatch(record['database']), 'Invalid database name')
    check(isinstance(record['owner_login'], str) and LOGIN.fullmatch(record['owner_login']), 'Invalid owner login')
    for key in DOCKER_FIELDS:
        check(isinstance(record[key], str) and DOCKER_NAME.fullmatch(record[key]), 'Invalid %s' % key)
    website = record['website_container']
    check(website is None or (isinstance(website, str) and DOCKER_NAME.fullmatch(website)), 'Invalid website_container')
    # The new system the host's website sends its enquiries to (gateway_config.py). An adopted
    # system's routing is its committed gateway file's own, so it is never marked here.
    check(isinstance(record['website_enquiries'], bool), 'website_enquiries must be true or false')
    check(not record['website_enquiries'] or (not adopted and website is not None),
          'Only a new system on a host with the website can receive the website enquiries')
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
    for address, network in ((record['db_ip'], 'db_subnet'), (record['rehearsal']['db_ip'], 'rehearsal.subnet')):
        try:
            ip = ipaddress.ip_address(address)
        except (TypeError, ValueError):
            raise RecordError('%s address is not an address' % network)
        check(ip in networks[network] and ip not in (networks[network].network_address, networks[network].broadcast_address),
              'The database address must be a host address inside %s' % network)
    return record


def check_host(records):
    """Systems on one host must not collide in names, addresses or network ranges."""
    by_host = {}
    for record in records:
        by_host.setdefault(record['host'], []).append(record)
    for host, group in by_host.items():
        seen = {}
        for record in group:
            values = [('hostname', name) for name in [record['hostname'], *record['aliases']]]
            values += [(key, record[key]) for key in DOCKER_FIELDS if key not in SHARED_ON_HOST]
            for key, value in values:
                check((key, value) not in seen, '%s %r is used by both %s and %s on %s'
                      % (key, value, seen.get((key, value)), record['name'], host))
                seen[(key, value)] = record['name']
        receivers = [record['name'] for record in group if record['website_enquiries']]
        check(len(receivers) <= 1, 'Only one system on %s can receive the website enquiries: %s' % (host, ', '.join(receivers)))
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
