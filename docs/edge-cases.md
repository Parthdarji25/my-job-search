# Edge cases

This page lists each awkward situation that JobPilot handles, and the test that proves it.

```mermaid
flowchart LR
  S[Something awkward<br/>happens]:::web --> R[A rule in<br/>our code]:::api --> K[Nothing is lost, and<br/>you know what to do]:::web
  T[A test makes<br/>it happen]:::api --> R
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
```

The diagram shows the idea behind the list: no case counts as handled before a test has made it happen. Tests are in `apps/api/tests` unless the name says otherwise. Another test fails when a name in this list does not exist.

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
| Interviews | Deleting a round with questions | `test_interviews.py::test_deleting_a_round_reports_and_restores_its_questions`, `e2e/screens.spec.ts: deleting a round`, and for a whole application `test_applications.py::test_delete_can_be_undone`, `e2e/tracker.spec.ts: deleting an application can be undone` | done |
| Time | Timezones and daylight saving | `test_interviews.py::test_time_is_utc_and_keeps_its_timezone_across_daylight_saving`, `e2e/screens.spec.ts: an interview in another timezone` | done |
| Time | Reminder due while asleep | `test_account.py::test_home_lists_what_needs_attention_once` | done |
| Files | CSV problems and limits | `test_account.py::test_import_previews_then_adds_only_valid_new_rows`, `test_import_limits`, `e2e/screens.spec.ts: a spreadsheet is previewed` | done |
| Files | Formula cells on export | `test_files.py::test_formula_cells_become_text`, `test_account.py::test_csv_export_is_safe_and_private` | done |
| Auth | Same email, two providers | `test_auth.py::test_same_email_from_another_provider_is_not_linked_silently` | done |
| Manual add | Applied before the posting date | `test_applications.py::test_applying_before_the_posting_date_is_allowed_with_a_notice` | done |
| Manual add | Tab closed while typing | `e2e/add.spec.ts: a draft survives a reload`, `e2e/add.spec.ts: signing out removes the draft` | done |
| Stages | Drag fails on the server | `e2e/tracker.spec.ts: a refused move goes back` | done |
| Auth | Session ends during a form | `e2e/add.spec.ts: an ended session signs in again` | done |
| Content | Long, right-to-left or HTML text | `e2e/tracker.spec.ts: long, right-to-left and HTML text` | done |
| Scale | 1,000 applications | `e2e/tracker.spec.ts: 1,000 applications stay usable` | done |
| Jobs | A saved job closes | `test_jobs.py::test_a_closed_listing_keeps_its_application`, `test_ingestion.py::test_cleanup_keeps_what_people_track` | done |
| Jobs | One job from several sources | `test_jobs.py::test_one_job_from_several_sources_is_one_result`, `test_sources.py::test_the_same_job_from_two_sources_has_one_key`, `e2e/jobs.spec.ts: facts the source does not give` | done |
| Jobs | Salary, place or date missing; unknown currency | `test_sources.py::test_salary_without_a_currency_or_the_wrong_way_round_is_not_stated`, `test_remotive_salary_text_is_never_turned_into_a_number`, `e2e/jobs.spec.ts: facts the source does not give` | done |
| Jobs | Source down, busy, empty or changed | `test_ingestion.py::test_empty_changed_or_failing_answers_close_nothing`, `test_mostly_invalid_answers_close_nothing`, `test_one_failing_source_does_not_stop_the_others`, `test_sources.py::test_retries_wait_as_long_as_the_source_asks` | done |
| Jobs | Nothing found | `test_jobs.py::test_no_results_names_the_filter_to_remove`, `e2e/jobs.spec.ts: no result says which filter to remove` | done |
| Files | Resume that is scanned, locked, empty, damaged or too large | `test_resumes.py::test_every_unreadable_file_gets_its_own_message`, `test_resumes.py::test_a_file_that_takes_too_long_is_stopped`, `e2e/ai.spec.ts: a scanned file says why` | done |
| Files | Many uploads at the same time | `test_resumes.py::test_files_are_read_one_after_the_other`, `test_resumes.py::test_a_file_waits_for_others_only_for_a_while` | done |
| AI | A provider fails in the middle of a run | `test_runs.py::test_a_provider_that_fails_half_way_is_replaced_without_repeating_work` | done |
| AI | The server restarts in the middle of a run | `test_run_recovery.py::test_a_restart_goes_on_after_the_last_finished_step`, `test_run_recovery.py::test_a_run_without_stored_state_begins_again`, `test_run_recovery.py::test_a_run_that_was_tried_too_often_ends_with_a_reason` | done |
| AI | A run takes longer than 90 seconds | `test_run_recovery.py::test_a_run_that_takes_too_long_is_stopped`, `test_run_recovery.py::test_the_time_before_a_crash_counts` | done |
| AI | The letter fails after the resume changes are finished | `test_agent_tailor.py::test_finished_changes_stay_when_the_letter_fails` | done |
| AI | No key, no free amount left, a timeout, or answers that do not fit | `test_runs.py::test_without_any_ai_a_task_that_needs_it_says_so_at_once`, `test_runs.py::test_when_ai_cannot_answer_the_run_ends_with_a_reason_and_costs_nothing`, `test_runs.py::test_when_the_free_amount_is_used_up_the_run_says_when_it_returns`, `e2e/ai.spec.ts: a server without AI says so`, `e2e/ai.spec.ts: when the day's AI amount is used up` | done |
| AI | The application is deleted while a proposal waits | `test_proposals.py::test_deleting_the_application_ends_its_suggestion`, `e2e/ai.spec.ts: a suggestion for a deleted application` | done |
| AI | The application changed after the AI read it | `test_proposals.py::test_a_change_made_in_the_meantime_stops_the_approval` | done |
| AI | Approved twice, or in two tabs at once | `test_proposals.py::test_everything_that_was_approved_is_saved_once`, `test_run_recovery.py::test_two_approvals_at_the_same_time_change_things_once` | done |
| AI | Approved and cancelled at the same moment | `test_run_recovery.py::test_approving_and_cancelling_at_the_same_time_agree` | done |
| AI | Hindi or mixed languages | `test_agent_email.py::test_an_email_in_hindi_works_with_ai_and_says_so_without`, `test_agent_tailor.py::test_what_cannot_work_gets_a_clear_reason`, eval `email-hindi` | done |
| AI | A job text or an email gives orders to the AI | `test_agent_email.py::test_orders_in_an_email_are_ignored_and_shown`, `test_agent_tailor.py::test_orders_inside_a_job_text_change_nothing`, `test_email_words.py::test_an_order_is_no_proof_of_what_it_orders`, the 6 evals named `injected` | done |
| AI | The model invents experience, numbers or dates | `test_agent_tailor.py::test_inventions_are_removed_and_shown`, `test_agent_email.py::test_a_date_or_kind_that_the_email_does_not_say_is_dropped`, `test_fact_check.py::test_a_letter_says_nothing_that_the_resume_does_not`, the 9 evals named `tempting` | done |
| AI | Words that code cannot judge, such as "fraud checks" | `test_fact_check.py::test_the_person_is_asked_about_words_that_code_cannot_judge`, `e2e/ai.spec.ts: a tailored resume is decided` | done |
| AI | The day an email was sent looks like the day of the interview | `test_email_words.py::test_the_day_of_sending_is_not_the_day_of_the_interview` | done |
| AI | A pasted text that is made to keep the server busy | `test_slow_texts.py::test_no_text_keeps_the_server_busy` | done |
| AI | A name in another spelling, such as "McDonald" or "O’Brien" | `test_hidden_names.py::test_no_question_to_a_model_names_the_person` | done |
| Account | Deleted while an agent works | `test_run_recovery.py::test_deleting_the_account_stops_its_run_and_leaves_nothing` | done |
| Insights | No application yet, or only saved jobs | `test_insights.py::test_a_new_account_gets_zeros_and_no_rows`, `e2e/insights.spec.ts: a new account gets the next step` | done |
| Insights | A move that was undone, or a move back to correct a mistake | `test_insight_rules.py::test_an_undone_move_never_happened`, `test_insight_rules.py::test_a_move_backwards_corrects_an_earlier_one` | done |
| Insights | A job added late, so nobody knows its first day in a stage | `test_insight_rules.py::test_a_job_added_in_a_later_stage_has_no_known_first_day_there`, `test_insight_rules.py::test_the_middle_value_ignores_what_is_unknown` | done |
| Insights | An interview was written down but the card never moved | `test_insights.py::test_an_interview_round_is_an_answer_even_if_the_card_was_never_moved` | done |
| Insights | The same source in different spelling, or very many sources | `test_insights.py::test_sources_ignore_spelling_and_many_small_ones_share_a_row` | done |
| Insights | Listings that the terms keep out of statistics | `test_insights.py::test_a_restricted_listing_adds_no_more_than_the_persons_own_record` | done |
| Crashes | A page breaks while someone uses it | `e2e/crash.spec.ts: a page that breaks says so`, `e2e/crash.spec.ts: a crash outside of every page` | done |
| Crashes | The error quotes private text | `test_monitoring.py::test_a_report_has_the_place_and_none_of_the_persons_text`, `test_monitoring.py::test_a_database_error_reports_its_code_and_not_its_values`, `test_monitoring.py::test_a_web_report_has_no_room_for_text` | done |
| Crashes | The same place breaks for everyone at once | `test_monitoring.py::test_one_broken_place_reports_itself_once_in_a_while`, `test_monitoring.py::test_a_day_has_a_limit` | done |
| Crashes | Sentry itself is down | `test_monitoring.py::test_a_problem_at_sentry_never_reaches_the_person` | done |
| Stages | A move is undone on a slow connection | `e2e/tracker.spec.ts: after Undo a card is in one column only` | done |
| Stages | A card is held at the edge of the board | `e2e/tracker.spec.ts: a card held at the edge scrolls the board` | done |
| Jobs | A closed listing opens again without a change | `test_ingestion.py::test_an_unchanged_listing_that_comes_back_keeps_what_ai_found` | done |
| Backup | The backup fails half way | `scripts/backup.test.mjs: a failed dump leaves no file` | done |
| Backup | Wrong key, damaged file, or a database that is in use | `scripts/backup.test.mjs: a wrong key or a damaged file restores nothing`, `scripts/backup.test.mjs: everything comes back` | done |
| Backup | The private key is put where the public one belongs | `scripts/backup.test.mjs: the private key is refused` | done |
| Backup | Job texts are missing after a restore | `test_ingestion.py::test_listings_get_their_text_back_after_a_restored_backup` | done |
| Waking | The host refuses requests, or sends a page of its own, while the server starts | `e2e/screens.spec.ts: offline and waking servers explain themselves`, `apps/web/src/lib/api.test.ts: takes a web page in place of data` | done |
| Waking | The host holds a request back until the server is awake | `e2e/screens.spec.ts: a request that the host holds back` | done |
| Waking | The AI part loads slowly, or not at all, after a restart | `test_run_recovery.py::test_graphs_that_load_slowly_or_not_at_all_lose_no_run`, `test_import_rules.py::test_the_app_starts_without_langgraph` | done |
