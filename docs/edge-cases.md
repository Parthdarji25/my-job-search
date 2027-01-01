# Edge cases

This page lists each awkward situation, what JobPilot does, and the test that proves it. Tests are in `apps/api/tests` unless the name says otherwise.

| Area | Case | Test | State |
|---|---|---|---|
| Manual add | Already tracked | `test_applications.py::test_duplicate_is_shown_and_can_be_added_anyway` | API done, screen to come |
| Manual add | Double click or retry | `test_races.py::test_simultaneous_saves_with_one_key_make_one_record` | done |
| Manual add | Applied date in the future | `test_applications.py::test_future_applied_date_is_refused` | done |
| Manual add | Tracking parameters, unsafe links | `test_text.py` | done |
| Manual add | Salary range or currency | `test_applications.py::test_links_and_salary_are_checked` | done |
| Stages | Backwards or skipping | `test_applications.py::test_moving_backwards_is_allowed_and_recorded` | done |
| Stages | Leaving Saved without a date | `test_applications.py::test_leaving_saved_asks_for_the_date_then_undo_restores_it` | API done, screen to come |
| Stages | Two tabs or devices | `test_races.py::test_simultaneous_moves_let_exactly_one_win` | API done, screen to come |
| Interviews | Questions without a round | `test_interviews.py::test_questions_without_a_round_get_one_undated_round` | API done, screen to come |
| Interviews | 50 messy pasted questions | `test_questions.py::test_fifty_messy_lines_become_clean_questions` | API done, screen to come |
| Interviews | Deleting a round with questions | `test_interviews.py::test_deleting_a_round_reports_and_restores_its_questions` | API done, screen to come |
| Time | Timezones and daylight saving | `test_interviews.py::test_time_is_utc_and_keeps_its_timezone_across_daylight_saving` | API done, screen to come |
| Time | Reminder due while asleep | `test_account.py::test_home_lists_what_needs_attention_once` | done |
| Files | CSV problems and limits | `test_account.py::test_import_previews_then_adds_only_valid_new_rows`, `test_import_limits` | API done, screen to come |
| Files | Formula cells on export | `test_files.py::test_formula_cells_become_text`, `test_account.py::test_csv_export_is_safe_and_private` | done |
| Auth | Same email, two providers | `test_auth.py::test_same_email_from_another_provider_is_not_linked_silently` | done |

The remaining cases need the job, AI or web parts and are added with them.
