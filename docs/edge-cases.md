# Edge cases

This page lists each awkward situation, what JobPilot does, and the test that proves it. Tests are in `apps/api/tests` unless the name says otherwise.

| Area | Case | Test | State |
|---|---|---|---|
| Manual add | Already tracked | `test_applications.py::test_duplicate_is_shown_and_can_be_added_anyway`, `e2e/add.spec.ts: a tracked job warns` | done |
| Manual add | Double click or retry | `test_races.py::test_simultaneous_saves_with_one_key_make_one_record` | done |
| Manual add | Applied date in the future | `test_applications.py::test_future_applied_date_is_refused` | done |
| Manual add | Tracking parameters, unsafe links | `test_text.py` | done |
| Manual add | Salary range or currency | `test_applications.py::test_links_and_salary_are_checked` | done |
| Stages | Backwards or skipping | `test_applications.py::test_moving_backwards_is_allowed_and_recorded` | done |
| Stages | Leaving Saved without a date | `test_applications.py::test_leaving_saved_asks_for_the_date_then_undo_restores_it`, `e2e/tracker.spec.ts: leaving Saved asks` | done |
| Stages | Two tabs or devices | `test_races.py::test_simultaneous_moves_let_exactly_one_win`, `e2e/tracker.spec.ts: an edit in another tab` | done |
| Interviews | Questions without a round | `test_interviews.py::test_questions_without_a_round_get_one_undated_round`, `e2e/screens.spec.ts: messy pasted questions` | done |
| Interviews | 50 messy pasted questions | `test_questions.py::test_fifty_messy_lines_become_clean_questions`, `e2e/screens.spec.ts: messy pasted questions` | done |
| Interviews | Deleting a round with questions | `test_interviews.py::test_deleting_a_round_reports_and_restores_its_questions`, `e2e/screens.spec.ts: deleting a round` | done |
| Time | Timezones and daylight saving | `test_interviews.py::test_time_is_utc_and_keeps_its_timezone_across_daylight_saving`, `e2e/screens.spec.ts: an interview in another timezone` | done |
| Time | Reminder due while asleep | `test_account.py::test_home_lists_what_needs_attention_once` | done |
| Files | CSV problems and limits | `test_account.py::test_import_previews_then_adds_only_valid_new_rows`, `test_import_limits`, `e2e/screens.spec.ts: a spreadsheet is previewed` | done |
| Files | Formula cells on export | `test_files.py::test_formula_cells_become_text`, `test_account.py::test_csv_export_is_safe_and_private` | done |
| Auth | Same email, two providers | `test_auth.py::test_same_email_from_another_provider_is_not_linked_silently` | done |
| Manual add | Applied before the posting date | `test_applications.py::test_applying_before_the_posting_date_is_allowed_with_a_notice` | done |
| Manual add | Tab closed while typing | `e2e/add.spec.ts: a draft survives a reload` | done |
| Stages | Drag fails on the server | `e2e/tracker.spec.ts: a refused move goes back` | done |
| Auth | Session ends during a form | `e2e/add.spec.ts: an ended session signs in again` | done |
| Content | Long, right-to-left or HTML text | `e2e/tracker.spec.ts: long, right-to-left and HTML text` | done |
| Scale | 1,000 applications | `e2e/tracker.spec.ts: 1,000 applications stay usable` | done |
| Jobs | A saved job closes | `test_jobs.py::test_a_closed_listing_keeps_its_application`, `test_ingestion.py::test_cleanup_keeps_what_people_track` | done |
| Jobs | One job from several sources | `test_jobs.py::test_one_job_from_several_sources_is_one_result`, `test_sources.py::test_the_same_job_from_two_sources_has_one_key`, `e2e/jobs.spec.ts: facts the source does not give` | done |
| Jobs | Salary, place or date missing; unknown currency | `test_sources.py::test_salary_without_a_currency_or_the_wrong_way_round_is_not_stated`, `test_remotive_salary_text_is_never_turned_into_a_number`, `e2e/jobs.spec.ts: facts the source does not give` | done |
| Jobs | Source down, busy, empty or changed | `test_ingestion.py::test_empty_changed_or_failing_answers_close_nothing`, `test_mostly_invalid_answers_close_nothing`, `test_one_failing_source_does_not_stop_the_others`, `test_sources.py::test_retries_wait_as_long_as_the_source_asks` | done |
| Jobs | Nothing found | `test_jobs.py::test_no_results_names_the_filter_to_remove`, `e2e/jobs.spec.ts: no result says which filter to remove` | done |

The resume, AI and account cases are added with those parts in Phase 4.
