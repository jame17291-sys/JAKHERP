# JAKH distribution boundary: review input

19 November 2026. This records evidence and the owner's statement, not a legal
opinion, copyright determination or new licence. No existing licence was changed.

## Owner statement received

The owner reports that they downloaded Odoo Community from the official download
site, then built JAKH themselves using OpenAI and Claude Pro. They report no other
developer, contractor or purchased product code beyond the standard foundation.
The owner subsequently confirmed that backend source has stayed in private
accounts and has not been made public or given to others. This is a reported
distribution history, not an independently verified account-history audit.
This answers the outside-contributor question; it does not make upstream code
original or prove every generated line is exclusively protectable.

OpenAI's current terms assign its rights, if any, in output to the user to the
extent permitted by law; they also address similar/non-unique and third-party
output. Anthropic describes customer output ownership under its consumer and
commercial terms. These provider arrangements do not extinguish underlying
open-source/third-party rights or settle copyrightability in every jurisdiction.
Review the terms that applied to the actual accounts and development dates.

Sources: [OpenAI terms](https://openai.com/policies/terms-of-use/),
[Anthropic's official IP commitment](https://www.anthropic.com/transparency/voluntary-commitments),
[upstream module compatibility guidance](https://apps.odoo.com/apps/upload),
[LGPL/GPL licence terms](https://www.gnu.org/licenses/lgpl%2Bgpl-3.0-standalone.html).

## Concrete source evidence

- `vendor.lock.json` pins the verified official Community 20.0 source archive,
  with LGPL-3.0 provenance. Public/free downloading does not remove its licence.
- Root `COPYRIGHT` currently applies LGPL v3 to JAKH addons and deployment tools.
  All thirteen addon manifests declare `LGPL-3`. Do not claim an existing
  proprietary no-redistribution contract for these files without further review.
- `scripts/build_framework_fork.py` explicitly modifies upstream engine files
  and preserves aliases/notices. Renaming the engine/package is not new authorship.
  Keep a separate, source-available upstream modification/notice bundle as required.
- `addons/jakh_meeting/controllers/recording.py` starts with an explicit Odoo
  LGPL/copyright/adaptation notice. It must be specifically reviewed and retained
  in the appropriate licensed boundary, rather than bulk-relabelled proprietary.
- A file-level review inventory of 1,075 committed maintained files was prepared
  from source commit `87c7018` before the prototype was added. The reusable scanner
  records hashes, first appearance in reachable Git history, declared addon licence
  and upstream-notice flags. Every file remains ownership/provenance `not_verified`;
  a missing notice is not evidence that a file is original. Review the chosen
  production release again before customer distribution.

## Required decision before customer distribution

Separate (a) upstream Community, its modifications and third-party code/notices,
(b) eligible independently authored JAKH additions, and (c) browser-delivered
assets whose source cannot be kept secret from users. Review addon dependencies,
copied/adapted code, generated material and prior recipients/licence grants.

For eligible independently owned JAKH code, have the commercial licence specify
permitted ERP use and implementation access, ownership, restrictions on onward
distribution/rebranding/resale, support/updates, termination and customer-data
export rights, while preserving mandatory upstream rights. Confirm the approved
module/file boundaries and distribution mechanism with qualified IP counsel.
Do not simply rename all manifests to a proprietary licence or strip attribution.

The separate actual-source builder is restricted to internal security evaluation,
with existing licences retained and customer distribution explicitly false. The
original fixture-only builder is unchanged. Encrypted deployment
does not provide an exception to licence obligations. Retain the old release's
legal/source materials and existing recipients' rights as applicable.

Rechecked primary sources on19November2026: the official
[20.0 source licence](https://github.com/odoo/odoo/blob/20.0/LICENSE) declares
LGPLv3. [LGPL section4](https://www.gnu.org/licenses/lgpl-3.0.en.html) requires
notices and one of its specified mechanisms for combined works, with modification,
recombination/relinking and applicable installation-information conditions.
Protecting independently eligible JAKH additions does not remove those rights.
An image that only accepts JAKH-approved framework hashes cannot be pronounced
compliant merely because matching upstream source is offered. The actual locking
mechanism and chosen code boundary still need a concrete distribution review.
