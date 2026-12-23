# jakh_meeting native tests

[Regression checklist](README.md) · 23 December 2026 · `470d3769`

Native test method results on the isolated packaged runtime. These are not separate English and Arabic browser runs. The module and class identify the automated case to repeat.

| Suite | Test | Result |
| --- | --- | --- |
| test_recording_access | TestRecordingAccess.test_audience | PASS |
| test_recording_access | TestRecordingAccess.test_latest_answer_before_the_end_decides | PASS |
| test_recording_access | TestRecordingAccess.test_nobody_changes_or_shares_the_media_directly | PASS |
| test_recording_access | TestRecordingAccess.test_nobody_rewrites_or_reshares_a_recording | PASS |
| test_recording_access | TestRecordingAccess.test_recording_administrators_stay_in_their_projects | PASS |
| test_recording_access | TestRecordingAccess.test_recording_events_stay_with_recording_administrators | PASS |
| test_recording_consent | TestRecordingConsent.test_announce_and_observed_are_idempotent | PASS |
| test_recording_consent | TestRecordingConsent.test_answers_are_kept_once_and_cannot_be_changed | PASS |
| test_recording_consent | TestRecordingConsent.test_approval_covers_the_version_the_approver_reviewed | PASS |
| test_recording_consent | TestRecordingConsent.test_demonstration_users_neither_record_nor_consent | PASS |
| test_recording_consent | TestRecordingConsent.test_every_start_tells_the_browsers | PASS |
| test_recording_consent | TestRecordingConsent.test_failed_and_refused_starts_are_logged_once | PASS |
| test_recording_consent | TestRecordingConsent.test_notice_needs_another_administrator_and_keeps_each_version | PASS |
| test_recording_consent | TestRecordingConsent.test_only_participants_in_the_call_answer_the_current_notice | PASS |
| test_recording_consent | TestRecordingConsent.test_participant_routes_are_closed_while_recording_is_off | PASS |
| test_recording_consent | TestRecordingConsent.test_reports_and_answers_are_bounded | PASS |
| test_recording_consent | TestRecordingConsent.test_state_gives_the_notice_in_the_callers_language | PASS |
| test_recording_policy | TestRecordingPolicy.test_attendees_cannot_take_over_the_meeting_scope | PASS |
| test_recording_policy | TestRecordingPolicy.test_groups_are_reviewed_additions_without_system_rights | PASS |
| test_recording_policy | TestRecordingPolicy.test_largest_recording_fits_the_attachment_size_column | PASS |
| test_recording_policy | TestRecordingPolicy.test_managed_scope_and_read_only_users | PASS |
| test_recording_policy | TestRecordingPolicy.test_meeting_scope_comes_from_the_calendar_event | PASS |
| test_recording_policy | TestRecordingPolicy.test_permissions_in_the_call_token_are_narrowed | PASS |
| test_recording_policy | TestRecordingPolicy.test_policy_matrix | PASS |
| test_recording_policy | TestRecordingPolicy.test_readiness_lines_never_show_values | PASS |
| test_recording_policy | TestRecordingPolicy.test_recording_address_uses_the_internal_listener | PASS |
| test_recording_policy | TestRecordingPolicy.test_switching_on_requires_readiness | PASS |
| test_recording_retention | TestRecordingRetention.test_consents_of_a_running_call_are_kept | PASS |
| test_recording_retention | TestRecordingRetention.test_deleting_a_conversation_checks_its_threads | PASS |
| test_recording_retention | TestRecordingRetention.test_deleting_a_conversation_respects_hold_and_consents | PASS |
| test_recording_retention | TestRecordingRetention.test_deleting_the_meeting_keeps_a_conversation_with_consents | PASS |
| test_recording_retention | TestRecordingRetention.test_expiry_discard_and_legal_hold | PASS |
| test_recording_retention | TestRecordingRetention.test_invitation_sentence_only_when_flagged | PASS |
| test_recording_retention | TestRecordingRetention.test_meeting_series_share_project_and_flag | PASS |
| test_recording_routes | TestRecordingRoutes.test_expired_upload_slot | PASS |
| test_recording_routes | TestRecordingRoutes.test_full_recording_flow | PASS |
| test_recording_routes | TestRecordingRoutes.test_only_the_starters_own_recent_announcement_counts | PASS |
| test_recording_routes | TestRecordingRoutes.test_policy_is_checked_again_when_the_sfu_asks | PASS |
| test_recording_routes | TestRecordingRoutes.test_refusals_are_logged | PASS |
| test_recording_routes | TestRecordingRoutes.test_routing_refusals_allocate_nothing | PASS |
| test_recording_routes | TestRecordingRoutes.test_unannounced_recording_is_flagged_and_posted | PASS |
