
import streamlit as st
from utils.sheets import get_sheets

from utils.auth import logout_user


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.title("Instructor Workspace")
st.caption("Manage your teaching responsibilities and academic activities.")


# ==================================================
# AUTHENTICATION AND ROLE VALIDATION
# ==================================================

if not st.session_state.get("user_authenticated"):
    st.error("Please log in to access the instructor workspace.")
    st.stop()

user_role = str(
    st.session_state.get("user_role", "")
).strip().casefold()

if user_role != "instructor":
    st.error("This workspace is only available to instructors.")
    st.stop()

staff_id = str(
    st.session_state.get("staff_id", "")
).strip()

user_id = str(
    st.session_state.get("user_id", "")
).strip()

if not staff_id or not user_id:
    st.error(
        "Your instructor session could not be verified. "
        "Please log out and log in again."
    )
    st.stop()


# ==================================================
# LOAD AND VERIFY STAFF PROFILE
# ==================================================

try:
    sheets = get_sheets()
    staff_sheet = sheets["staff"]

    staff_records = staff_sheet.get_all_records(
        default_blank=""
    )

    matching_staff = [
        staff for staff in staff_records
        if str(staff.get("staff_id", "")).strip() == staff_id
        and str(staff.get("user_id", "")).strip() == user_id
        and str(staff.get("role", "")).strip().casefold() == "instructor"
    ]

    if len(matching_staff) != 1:
        st.error(
            "Your staff profile could not be verified. "
            "Please contact the Academy Manager."
        )
        st.stop()

    instructor = matching_staff[0]

    if str(instructor.get("status", "")).strip().casefold() != "active":
        st.error(
            "Your instructor account is not currently active. "
            "Please contact the Academy Manager."
        )
        st.stop()

except Exception as e:
    st.error("Unable to load your instructor profile.")
    st.exception(e)
    st.stop()


# ==================================================
# PROFILE HEADER
# ==================================================

full_name = str(instructor.get("full_name", "")).strip()
email = str(instructor.get("email_address", "")).strip()
username = str(instructor.get("username", "")).strip()
school_id = str(instructor.get("school_id", "")).strip()

# Resolve school name
schools_sheet = sheets["schools"]
school_records = schools_sheet.get_all_records(default_blank="")

matching_schools = [
    school for school in school_records
    if str(school.get("school_id", "")).strip() == school_id
]

school_name = (
    str(matching_schools[0].get("school_name", "")).strip()
    if len(matching_schools) == 1
    else "School not found"
)
st.markdown(f"### Welcome, {full_name}")

st.caption(
    "Your instructor account and academic workspace."
)

col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Staff ID", staff_id)

with col2:
    st.metric("Role", "Instructor")

with col3:
    st.metric("Account Status", "Active")


# ==================================================
# PROFILE DETAILS
# ==================================================

with st.expander("My Staff Profile", expanded=True):

    col1, col2 = st.columns(2)

    with col1:
        st.text_input(
            "Full Name",
            value=full_name,
            disabled=True
        )

        st.text_input(
            "Email Address",
            value=email,
            disabled=True
        )

    with col2:
        st.text_input(
            "Username",
            value=username,
            disabled=True
        )

        st.text_input(
            "School",
            value=school_name,
            disabled=True
        )


# ==================================================
# INSTRUCTOR WORKSPACE
# ==================================================

st.divider()

# ==================================================
# INSTRUCTOR WORKSPACE
# ==================================================

st.divider()

st.subheader("Academic Workspace")

st.info(
    "Access learning materials available to your school, "
    "create academic assignments and manage student "
    "submissions and grading."
)

tab1, tab2, tab3 = st.tabs(
    [
        "Lessons",
        "Assignments",
        "Submissions & Grading"
    ]
)


# Account Logout section
st.divider()
st.subheader("Account")

if st.button(
    "🚪 Logout",
    key="instructor",
    use_container_width=True,
):
    logout_user()
    st.switch_page("pages/0_Login.py")


# ==================================================
# TAB 1: LESSONS
# ==================================================

with tab1:
    st.subheader("Available Lessons")

    st.caption(
        "View published Foundations lessons made available "
        "to your school. Learning content is managed by the "
        "Academy Manager."
    )

    try:
        learning_content_sheet = sheets["learning_content"]
        learning_assignments_sheet = sheets["learning_assignments"]

        content_records = learning_content_sheet.get_all_records(
            default_blank=""
        )

        learning_assignment_records = (
            learning_assignments_sheet.get_all_records(
                default_blank=""
            )
        )

        # ------------------------------------------
        # Helper: interpret Google Sheets booleans
        # ------------------------------------------

        def is_true(value):
            return str(value).strip().casefold() in (
                "true", "1", "yes"
            )

        # ------------------------------------------
        # Get active Foundations lessons assigned
        # to the instructor's school
        # ------------------------------------------

        available_content_ids = {
            str(record.get("content_id", "")).strip()
            for record in learning_assignment_records
            if str(record.get("school_id", "")).strip() == school_id
            and str(
                record.get("programme_type", "")
            ).strip().casefold() == "foundations"
            and is_true(record.get("is_active", ""))
            and str(record.get("content_id", "")).strip()
        }

        # ------------------------------------------
        # Match assignments to published content
        # ------------------------------------------

        available_lessons = [
            content for content in content_records
            if str(content.get("content_id", "")).strip()
            in available_content_ids
            and is_true(content.get("is_published", ""))
            and str(
                content.get("programme_type", "")
            ).strip().casefold() == "foundations"
        ]

        # Remove duplicate content records by content_id
        unique_lessons = {}
        for lesson in available_lessons:
            content_id = str(
                lesson.get("content_id", "")
            ).strip()

            unique_lessons[content_id] = lesson

        available_lessons = list(unique_lessons.values())

        # Sort by week and sequence
        available_lessons.sort(
            key=lambda lesson: (
                str(lesson.get("week", "")),
                int(lesson.get("sequence") or 0)
            )
        )

        # ------------------------------------------
        # Display lesson summary
        # ------------------------------------------

        st.metric(
            "Available Foundations Lessons",
            len(available_lessons)
        )

        if not available_lessons:
            st.info(
                "There are currently no published Foundations "
                "lessons assigned to your school."
            )

        else:
            for lesson in available_lessons:

                title = str(
                    lesson.get("title", "Untitled Lesson")
                ).strip()

                description = str(
                    lesson.get("description", "")
                ).strip()

                week = str(
                    lesson.get("week", "")
                ).strip()

                duration = str(
                    lesson.get("duration_minutes", "")
                ).strip()

                sequence = str(
                    lesson.get("sequence", "")
                ).strip()

                video_id = str(
                    lesson.get("youtube_video_id", "")
                ).strip()

                with st.expander(
                    f"Week {week} | {title}",
                    expanded=False
                ):
                    st.write(description or "No description available.")

                    col1, col2 = st.columns(2)

                    with col1:
                        st.caption(f"Programme: Foundations")
                        st.caption(f"Week: {week or 'Not specified'}")

                    with col2:
                        st.caption(
                            f"Duration: {duration} minutes"
                            if duration else "Duration: Not specified"
                        )
                        st.caption(
                            f"Sequence: {sequence}"
                            if sequence else "Sequence: Not specified"
                        )

                    if video_id:
                        video_url = (
                            f"https://www.youtube.com/watch?v={video_id}"
                        )

                        st.link_button(
                            "Open Learning Video",
                            video_url
                        )
                    else:
                        st.warning(
                            "This lesson does not have a YouTube "
                            "video ID recorded."
                        )

    except Exception as e:
        st.error("Unable to load available learning content.")
        st.exception(e)


# ==================================================
# TAB 2: ACADEMIC ASSIGNMENTS
# ==================================================

with tab2:
    from datetime import datetime, date
    import uuid

    st.subheader("Academic Assignments")

    st.caption(
        "Create and manage academic assignments for students "
        "enrolled in your school's programmes."
    )

    st.info(
        "Assignments are available to all eligible students "
        "in the relevant programme, regardless of cohort. "
        "Create a new assignment when major changes are required."
    )

    # --------------------------------------------------
    # LOAD ASSIGNMENT AND LEARNING CONTENT DATA
    # --------------------------------------------------

    try:
        assignments_sheet = sheets["assignments"]
        learning_content_sheet = sheets["learning_content"]
        learning_assignments_sheet = sheets["learning_assignments"]

        assignment_headers = assignments_sheet.row_values(1)

        required_headers = [
            "assignment_id",
            "assignment_title",
            "event_id",
            "cohort_id",
            "assignment_type",
            "instructions",
            "submission_type",
            "due_date",
            "max_score",
            "points_available",
            "status",
            "created_by",
            "created_at",
            "updated_at",
            "updated_by",
            "published_at",
            "content_id",
            "school_id",
            "programme_type"
        ]

        missing_headers = [
            header for header in required_headers
            if header not in assignment_headers
        ]

        if missing_headers:
            st.error(
                "The assignments worksheet is missing these columns: "
                + ", ".join(missing_headers)
            )
            st.stop()

        assignment_records = assignments_sheet.get_all_records(
            default_blank=""
        )

        content_records = learning_content_sheet.get_all_records(
            default_blank=""
        )

        learning_assignment_records = (
            learning_assignments_sheet.get_all_records(
                default_blank=""
            )
        )

        def is_true(value):
            return str(value).strip().casefold() in (
                "true", "1", "yes"
            )

        def safe_number(value, default=0):
            try:
                return float(value)
            except (TypeError, ValueError):
                return default

        # --------------------------------------------------
        # GET PUBLISHED LESSONS AVAILABLE TO THIS SCHOOL
        # --------------------------------------------------

        available_content_ids = {
            str(record.get("content_id", "")).strip()
            for record in learning_assignment_records
            if str(record.get("school_id", "")).strip() == school_id
            and str(
                record.get("programme_type", "")
            ).strip().casefold() == "foundations"
            and is_true(record.get("is_active", ""))
            and str(record.get("content_id", "")).strip()
        }

        available_lessons = [
            content for content in content_records
            if str(content.get("content_id", "")).strip()
            in available_content_ids
            and is_true(content.get("is_published", ""))
            and str(
                content.get("programme_type", "")
            ).strip().casefold() == "foundations"
        ]

        # Remove duplicate lessons
        unique_lessons = {}

        for lesson in available_lessons:
            content_id = str(
                lesson.get("content_id", "")
            ).strip()

            unique_lessons[content_id] = lesson

        available_lessons = list(unique_lessons.values())

        available_lessons.sort(
            key=lambda lesson: (
                str(lesson.get("week", "")),
                safe_number(lesson.get("sequence"))
            )
        )

        lesson_options = {
            "-- Select a lesson --": ""
        }

        for lesson in available_lessons:
            content_id = str(
                lesson.get("content_id", "")
            ).strip()

            week = str(lesson.get("week", "")).strip()
            title = str(
                lesson.get("title", "Untitled Lesson")
            ).strip()

            label = f"Week {week} | {title} ({content_id})"

            lesson_options[label] = content_id

        # ==================================================
        # SECTION A: CREATE ASSIGNMENT
        # ==================================================

        st.divider()
        st.subheader("Create New Assignment")

        with st.form("create_academic_assignment"):

            assignment_title = st.text_input(
                "Assignment Title",
                placeholder="e.g. AgroVest Dataset Exploration"
            )

            col1, col2 = st.columns(2)

            with col1:
                programme_type = st.selectbox(
                    "Programme",
                    ["Foundations", "Advanced"]
                )

            with col2:
                assignment_type = st.selectbox(
                    "Assignment Type",
                    ["Lesson-linked", "Independent"]
                )

            selected_content_id = ""

            if assignment_type == "Lesson-linked":

                if programme_type != "Foundations":
                    st.warning(
                        "Lesson-linked assignments are currently "
                        "available for Foundations lessons. "
                        "Advanced assignments should be independent."
                    )

                elif not available_lessons:
                    st.warning(
                        "There are no published Foundations lessons "
                        "currently assigned to your school."
                    )

                else:
                    selected_lesson = st.selectbox(
                        "Link to Lesson",
                        options=list(lesson_options.keys())
                    )

                    selected_content_id = lesson_options[
                        selected_lesson
                    ]

            instructions = st.text_area(
                "Assignment Instructions",
                placeholder=(
                    "Explain what students are expected to do, "
                    "the requirements and expected deliverables."
                ),
                height=180
            )

            submission_type = st.selectbox(
                "Submission Requirement",
                [
                  
                    "url",
                    "text",
                    "notes",
                    "text/notes",
                    "url + notes"
]
            )

            col3, col4 = st.columns(2)

            with col3:
                max_score = st.number_input(
                    "Maximum Academic Score",
                    min_value=1.0,
                    value=10.0,
                    step=1.0
                )

            with col4:
                points_available = st.number_input(
                    "SAES Engagement Points",
                    min_value=0,
                    value=0,
                    step=1
                )

            set_due_date = st.checkbox(
                "Set an assignment deadline"
            )

            due_date = None

            if set_due_date:
                due_date = st.date_input(
                    "Submission Deadline",
                    value=date.today()
                )

            event_id = st.text_input(
                "Related Event ID (Optional)",
                placeholder="Leave blank if not linked to an event"
            )

            initial_status = st.selectbox(
                "Save As",
                ["Draft", "Published"]
            )

            st.caption(
                "Published assignments become visible to eligible "
                "students in the selected school and programme. "
                "Draft assignments remain private to staff."
            )

            submitted = st.form_submit_button(
                "Create Assignment",
                type="primary",
                use_container_width=True
            )

        if submitted:

            errors = []

            if not assignment_title.strip():
                errors.append("Enter an assignment title.")

            if not instructions.strip():
                errors.append("Enter the assignment instructions.")

            if (
                assignment_type == "Lesson-linked"
                and programme_type == "Foundations"
                and not selected_content_id
            ):
                errors.append("Select a lesson for this assignment.")

            if (
                assignment_type == "Lesson-linked"
                and programme_type == "Advanced"
            ):
                errors.append(
                    "Advanced assignments must currently be independent."
                )

            if errors:
                for error in errors:
                    st.error(error)

            else:
                now = datetime.now().astimezone().isoformat(
                    timespec="seconds"
                )

                assignment_id = (
                    "ASN-" + uuid.uuid4().hex[:10].upper()
                )

                assignment_record = {
                    "assignment_id": assignment_id,
                    "assignment_title": assignment_title.strip(),
                    "event_id": event_id.strip(),
                    "cohort_id": "",
                    "assignment_type": assignment_type,
                    "instructions": instructions.strip(),
                    "submission_type": submission_type,
                    "due_date": (
                        due_date.isoformat()
                        if due_date else ""
                    ),
                    "max_score": max_score,
                    "points_available": points_available,
                    "status": initial_status,
                    "created_by": staff_id,
                    "created_at": now,
                    "updated_at": now,
                    "updated_by": staff_id,
                    "published_at": (
                        now if initial_status == "Published" else ""
                    ),
                    "content_id": selected_content_id,
                    "school_id": school_id,
                    "programme_type": programme_type
                }

                new_row = [
                    assignment_record.get(header, "")
                    for header in assignment_headers
                ]

                try:
                    assignments_sheet.append_row(
                        new_row,
                        value_input_option="USER_ENTERED"
                    )

                    st.success(
                        f"Assignment created successfully! "
                        f"Assignment ID: {assignment_id}"
                    )

                    st.rerun()

                except Exception as e:
                    st.error("Unable to save the assignment.")
                    st.exception(e)

        # ==================================================
        # SECTION B: MANAGE EXISTING ASSIGNMENTS
        # ==================================================

        
        # ==================================================
        # SECTION B: MANAGE EXISTING ASSIGNMENTS
        # ==================================================

        st.divider()
        st.subheader("Manage Assignments")

        # --------------------------------------------------
        # LOAD SUBMISSION DATA
        # --------------------------------------------------

        submissions_sheet = sheets["assignment_submissions"]

        submission_records = submissions_sheet.get_all_records(
            default_blank=""
        )

        submission_headers = submissions_sheet.row_values(1)

        required_submission_headers = [
            "submission_id",
            "assignment_id",
            "student_id"
        ]

        missing_submission_headers = [
            header for header in required_submission_headers
            if header not in submission_headers
        ]

        if missing_submission_headers:
            st.error(
                "The assignment_submissions worksheet is missing: "
                + ", ".join(missing_submission_headers)
            )
            st.stop()

        # Count actual submission records per assignment.
        submission_counts = {}

        for submission in submission_records:

            current_assignment_id = str(
                submission.get("assignment_id", "")
            ).strip()

            submission_id = str(
                submission.get("submission_id", "")
            ).strip()

            if current_assignment_id and submission_id:
                submission_counts[current_assignment_id] = (
                    submission_counts.get(current_assignment_id, 0) + 1
                )

        # --------------------------------------------------
        # FILTER ASSIGNMENTS BY SCHOOL
        # --------------------------------------------------

        school_assignments = [
            record for record in assignment_records
            if str(record.get("school_id", "")).strip() == school_id
        ]

        # --------------------------------------------------
        # IDENTIFY LATEST PUBLISHED ASSIGNMENT PER LESSON
        # --------------------------------------------------

        latest_lesson_assignments = {}

        for record in school_assignments:

            if str(record.get("status", "")).strip().casefold() != "published":
                continue

            content_id = str(
                record.get("content_id", "")
            ).strip()

            if not content_id:
                continue

            key = (
                content_id,
                str(record.get("programme_type", "")).strip().casefold()
            )

            published_at = str(
                record.get("published_at", "")
            ).strip()

            current = latest_lesson_assignments.get(key)

            if current is None or published_at > str(
                current.get("published_at", "")
            ):
                latest_lesson_assignments[key] = record

        # --------------------------------------------------
        # SORT AND FILTER
        # --------------------------------------------------

        school_assignments.sort(
            key=lambda record: str(
                record.get("created_at", "")
            ),
            reverse=True
        )

        col_filter, col_summary = st.columns([2, 1])

        with col_filter:
            status_filter = st.selectbox(
                "Filter Assignments",
                ["All", "Draft", "Published", "Closed"],
                key="manage_assignment_status_filter"
            )

        if status_filter != "All":
            displayed_assignments = [
                record for record in school_assignments
                if str(record.get("status", "")).strip().casefold()
                == status_filter.casefold()
            ]
        else:
            displayed_assignments = school_assignments

        with col_summary:
            st.metric(
                "Total Assignments",
                len(school_assignments)
            )

        st.caption(
            "Assignments can be edited while they have no student "
            "submissions. Once a submission is received, their "
            "assessment details are protected."
        )

        if not displayed_assignments:

            st.info("No assignments found for your school.")

        else:

            header_map = {
                name: index + 1
                for index, name in enumerate(assignment_headers)
            }

            for assignment in displayed_assignments:

                assignment_id = str(
                    assignment.get("assignment_id", "")
                ).strip()

                title = str(
                    assignment.get("assignment_title", "")
                ).strip()

                status = str(
                    assignment.get("status", "Unknown")
                ).strip()

                content_id = str(
                    assignment.get("content_id", "")
                ).strip()

                programme = str(
                    assignment.get("programme_type", "")
                ).strip()

                assignment_type_label = str(
                    assignment.get("assignment_type", "")
                ).strip()

                submission_count = submission_counts.get(
                    assignment_id, 0
                )

                is_latest = False

                if content_id:

                    latest_key = (
                        content_id,
                        programme.casefold()
                    )

                    latest_record = latest_lesson_assignments.get(
                        latest_key
                    )

                    is_latest = (
                        latest_record is not None
                        and str(
                            latest_record.get("assignment_id", "")
                        ).strip() == assignment_id
                    )

                label = f"{title} | {programme} | {status}"

                if is_latest:
                    label += " | Latest for lesson"

                label += f" | {submission_count} submission(s)"

                with st.expander(label):

                    # --------------------------------------
                    # ASSIGNMENT DETAILS
                    # --------------------------------------

                    st.write(
                        assignment.get("instructions", "")
                    )

                    col_a, col_b = st.columns(2)

                    with col_a:
                        st.caption(
                            f"Assignment ID: {assignment_id}"
                        )
                        st.caption(
                            f"Type: {assignment_type_label}"
                        )
                        st.caption(
                            f"Programme: {programme}"
                        )

                    with col_b:
                        st.caption(
                            f"Maximum score: "
                            f"{assignment.get('max_score', 0)}"
                        )
                        st.caption(
                            f"Engagement points: "
                            f"{assignment.get('points_available', 0)}"
                        )
                        st.caption(
                            f"Due date: "
                            f"{assignment.get('due_date') or 'No deadline'}"
                        )

                    if content_id:
                        st.caption(
                            f"Linked lesson ID: {content_id}"
                        )
                    else:
                        st.caption("Independent assignment")

                    st.caption(
                        f"Created: {assignment.get('created_at', '')}"
                    )

                    st.caption(
                        f"Student submissions received: {submission_count}"
                    )

                    # --------------------------------------
                    # EDIT PERMISSION
                    # --------------------------------------

                    can_edit = (
                        status.casefold() in ("draft", "published")
                        and submission_count == 0
                    )

                    if can_edit:

                        st.success(
                            "This assignment can still be edited."
                        )

                        # Prepare existing deadline.
                        existing_due_date = str(
                            assignment.get("due_date", "")
                        ).strip()

                        parsed_due_date = date.today()

                        if existing_due_date:
                            try:
                                parsed_due_date = date.fromisoformat(
                                    existing_due_date[:10]
                                )
                            except ValueError:
                                pass

                        with st.form(
                            f"edit_assignment_form_{assignment_id}"
                        ):

                            st.markdown("**Edit Assignment Details**")

                            edit_title = st.text_input(
                                "Assignment Title",
                                value=title,
                                key=f"edit_title_{assignment_id}"
                            )

                            edit_instructions = st.text_area(
                                "Assignment Instructions",
                                value=str(
                                    assignment.get("instructions", "")
                                ),
                                height=180,
                                key=f"edit_instructions_{assignment_id}"
                            )

                            edit_submission_type = st.selectbox(
                                "Submission Requirement",
                                [
                                    "url",
                                    "text",
                                    "notes",
                                    "text/notes",
                                    "url + notes"
                                ],
                                index=(
                                    [
                                        "url",
                                        "text",
                                        "notes",
                                        "text/notes",
                                        "url + notes"
                                    ].index(
                                        str(
                                            assignment.get(
                                                "submission_type", "url"
                                            )
                                        )
                                    )
                                    if str(
                                        assignment.get(
                                            "submission_type", "url"
                                        )
                                    ) in [
                                        "url",
                                        "text",
                                        "notes",
                                        "text/notes",
                                        "url + notes"
                                    ]
                                    else 0
                                ),
                                key=f"edit_submission_type_{assignment_id}"
                            )

                            col_edit1, col_edit2 = st.columns(2)

                            with col_edit1:
                                edit_max_score = st.number_input(
                                    "Maximum Academic Score",
                                    min_value=1.0,
                                    value=max(
                                        1.0,
                                        safe_number(
                                            assignment.get("max_score", 10),
                                            10
                                        )
                                    ),
                                    step=1.0,
                                    key=f"edit_max_score_{assignment_id}"
                                )

                            with col_edit2:
                                edit_points = st.number_input(
                                    "SAES Engagement Points",
                                    min_value=0,
                                    value=max(
                                        0,
                                        int(
                                            safe_number(
                                                assignment.get(
                                                    "points_available", 0
                                                )
                                            )
                                        )
                                    ),
                                    step=1,
                                    key=f"edit_points_{assignment_id}"
                                )

                            edit_set_due_date = st.checkbox(
                                "Set an assignment deadline",
                                value=bool(existing_due_date),
                                key=f"edit_set_due_{assignment_id}"
                            )

                            edit_due_date = None

                            if edit_set_due_date:
                                edit_due_date = st.date_input(
                                    "Submission Deadline",
                                    value=parsed_due_date,
                                    key=f"edit_due_date_{assignment_id}"
                                )

                            edit_event_id = st.text_input(
                                "Related Event ID (Optional)",
                                value=str(
                                    assignment.get("event_id", "")
                                ),
                                key=f"edit_event_{assignment_id}"
                            )

                            save_edit = st.form_submit_button(
                                "Save Changes",
                                type="primary",
                                use_container_width=True
                            )

                        if save_edit:

                            edit_errors = []

                            if not edit_title.strip():
                                edit_errors.append(
                                    "Assignment title cannot be empty."
                                )

                            if not edit_instructions.strip():
                                edit_errors.append(
                                    "Assignment instructions cannot be empty."
                                )

                            if edit_errors:

                                for error in edit_errors:
                                    st.error(error)

                            else:

                                try:
                                    # Re-read submissions immediately
                                    # before saving to avoid relying only
                                    # on the earlier page-load snapshot.

                                    latest_submissions = (
                                        submissions_sheet.get_all_records(
                                            default_blank=""
                                        )
                                    )

                                    has_new_submission = any(
                                        str(
                                            item.get("assignment_id", "")
                                        ).strip() == assignment_id
                                        and str(
                                            item.get("submission_id", "")
                                        ).strip()
                                        for item in latest_submissions
                                    )

                                    if has_new_submission:

                                        st.error(
                                            "This assignment has received "
                                            "a submission and can no longer "
                                            "be edited."
                                        )

                                        st.rerun()

                                    # Find the assignment's actual row.
                                    latest_assignment_records = (
                                        assignments_sheet.get_all_records(
                                            default_blank=""
                                        )
                                    )

                                    matching_rows = [
                                        index + 2
                                        for index, item in enumerate(
                                            latest_assignment_records
                                        )
                                        if str(
                                            item.get("assignment_id", "")
                                        ).strip() == assignment_id
                                        and str(
                                            item.get("school_id", "")
                                        ).strip() == school_id
                                    ]

                                    if len(matching_rows) != 1:
                                        st.error(
                                            "Unable to identify one unique "
                                            "assignment record. No changes "
                                            "were saved."
                                        )
                                        st.stop()

                                    row_index = matching_rows[0]

                                    now = datetime.now().astimezone().isoformat(
                                        timespec="seconds"
                                    )

                                    updates = {
                                        "assignment_title": edit_title.strip(),
                                        "instructions": edit_instructions.strip(),
                                        "submission_type": edit_submission_type,
                                        "due_date": (
                                            edit_due_date.isoformat()
                                            if edit_due_date else ""
                                        ),
                                        "max_score": edit_max_score,
                                        "points_available": edit_points,
                                        "event_id": edit_event_id.strip(),
                                        "updated_at": now,
                                        "updated_by": staff_id
                                    }

                                    for field, value in updates.items():

                                        assignments_sheet.update_cell(
                                            row_index,
                                            header_map[field],
                                            value
                                        )

                                    st.success(
                                        "Assignment updated successfully."
                                    )

                                    st.rerun()

                                except Exception as e:
                                    st.error(
                                        "Unable to update the assignment."
                                    )
                                    st.exception(e)

                    elif submission_count > 0:

                        st.warning(
                            "Editing is locked because this assignment "
                            "has received student submissions. "
                            "Create a new assignment if substantial "
                            "changes are required."
                        )

                    else:

                        st.info(
                            "This assignment is closed. It cannot be "
                            "edited through this workspace."
                        )

                    # --------------------------------------
                    # ASSIGNMENT STATUS MANAGEMENT
                    # --------------------------------------

                    if status.casefold() in ("draft", "published"):

                        col_x, col_y = st.columns(2)

                        if status.casefold() == "draft":

                            with col_x:

                                if st.button(
                                    "Publish Assignment",
                                    key=f"publish_{assignment_id}",
                                    use_container_width=True
                                ):

                                    try:
                                        row_index = next(
                                            index + 2
                                            for index, record in enumerate(
                                                assignment_records
                                            )
                                            if str(
                                                record.get("assignment_id", "")
                                            ).strip() == assignment_id
                                            and str(
                                                record.get("school_id", "")
                                            ).strip() == school_id
                                        )

                                        now = datetime.now().astimezone().isoformat(
                                            timespec="seconds"
                                        )

                                        assignments_sheet.update_cell(
                                            row_index,
                                            header_map["status"],
                                            "Published"
                                        )

                                        assignments_sheet.update_cell(
                                            row_index,
                                            header_map["published_at"],
                                            now
                                        )

                                        assignments_sheet.update_cell(
                                            row_index,
                                            header_map["updated_at"],
                                            now
                                        )

                                        assignments_sheet.update_cell(
                                            row_index,
                                            header_map["updated_by"],
                                            staff_id
                                        )

                                        st.success(
                                            "Assignment published."
                                        )

                                        st.rerun()

                                    except Exception as e:
                                        st.error(
                                            "Unable to publish assignment."
                                        )
                                        st.exception(e)

                        if status.casefold() == "published":

                            with col_x:
                                st.success("Currently published")

                        with col_y:

                            if st.button(
                                "Close Assignment",
                                key=f"close_{assignment_id}",
                                use_container_width=True
                            ):

                                try:
                                    row_index = next(
                                        index + 2
                                        for index, record in enumerate(
                                            assignment_records
                                        )
                                        if str(
                                            record.get("assignment_id", "")
                                        ).strip() == assignment_id
                                        and str(
                                            record.get("school_id", "")
                                        ).strip() == school_id
                                    )

                                    now = datetime.now().astimezone().isoformat(
                                        timespec="seconds"
                                    )

                                    assignments_sheet.update_cell(
                                        row_index,
                                        header_map["status"],
                                        "Closed"
                                    )

                                    assignments_sheet.update_cell(
                                        row_index,
                                        header_map["updated_at"],
                                        now
                                    )

                                    assignments_sheet.update_cell(
                                        row_index,
                                        header_map["updated_by"],
                                        staff_id
                                    )

                                    st.success(
                                        "Assignment closed successfully."
                                    )

                                    st.rerun()

                                except Exception as e:
                                    st.error(
                                        "Unable to close assignment."
                                    )
                                    st.exception(e)

    except Exception as e:
        st.error(
            "Unable to load the Academic Assignments workspace."
        )
        st.exception(e)


# ==================================================
# TAB 3: SUBMISSIONS & GRADING
# ==================================================

with tab3:
    from datetime import datetime

    st.subheader("Student Submissions")

    st.caption(
        "Review student submissions, award academic scores "
        "and provide feedback."
    )

    # --------------------------------------------------
    # VERIFY INSTRUCTOR SCHOOL
    # --------------------------------------------------

    grading_school_id = str(
        instructor.get("school_id", "")
    ).strip()

    if not grading_school_id:
        st.error(
            "Your instructor profile has no assigned school. "
            "Please contact the Academy Manager."
        )
        st.stop()

    # --------------------------------------------------
    # LOAD REQUIRED WORKSHEETS
    # --------------------------------------------------

    try:
        grading_submissions_sheet = sheets[
            "assignment_submissions"
        ]

        grading_assignments_sheet = sheets[
            "assignments"
        ]

        grading_students_sheet = sheets[
            "students"
        ]

        grading_submission_headers = (
            grading_submissions_sheet.row_values(1)
        )

        grading_assignment_headers = (
            grading_assignments_sheet.row_values(1)
        )

        required_grading_submission_headers = [
            "submission_id",
            "assignment_id",
            "student_id",
            "submitted_at",
            "submission_url",
            "submission_notes",
            "submission_status",
            "attempt_number",
            "score",
            "feedback",
            "reviewer_id",
            "reviewed_at"
        ]

        required_grading_assignment_headers = [
            "assignment_id",
            "assignment_title",
            "instructions",
            "submission_type",
            "max_score",
            "due_date",
            "status",
            "school_id",
            "programme_type"
        ]

        missing_grading_headers = [
            header
            for header in required_grading_submission_headers
            if header not in grading_submission_headers
        ]

        missing_assignment_headers = [
            header
            for header in required_grading_assignment_headers
            if header not in grading_assignment_headers
        ]

        if missing_grading_headers:
            st.error(
                "The assignment_submissions worksheet is missing: "
                + ", ".join(missing_grading_headers)
            )
            st.stop()

        if missing_assignment_headers:
            st.error(
                "The assignments worksheet is missing: "
                + ", ".join(missing_assignment_headers)
            )
            st.stop()

        # --------------------------------------------------
        # LOAD RECORDS
        # --------------------------------------------------

        grading_submission_records = (
            grading_submissions_sheet.get_all_records(
                default_blank=""
            )
        )

        grading_assignment_records = (
            grading_assignments_sheet.get_all_records(
                default_blank=""
            )
        )

        grading_student_records = (
            grading_students_sheet.get_all_records(
                default_blank=""
            )
        )

        # --------------------------------------------------
        # CREATE LOOKUP MAPS
        # --------------------------------------------------

        grading_assignment_map = {}

        for assignment in grading_assignment_records:

            current_assignment_id = str(
                assignment.get("assignment_id", "")
            ).strip()

            current_school_id = str(
                assignment.get("school_id", "")
            ).strip()

            if (
                current_assignment_id
                and current_school_id == grading_school_id
            ):
                grading_assignment_map[
                    current_assignment_id
                ] = assignment

        grading_student_map = {}

        for student_record in grading_student_records:

            current_student_id = str(
                student_record.get("student_id", "")
            ).strip()

            if current_student_id:
                grading_student_map[
                    current_student_id
                ] = student_record

        # --------------------------------------------------
        # IDENTIFY ELIGIBLE SUBMISSIONS
        # --------------------------------------------------

        eligible_submissions = []

        for row_number, submission in enumerate(
            grading_submission_records,
            start=2
        ):

            current_submission_id = str(
                submission.get("submission_id", "")
            ).strip()

            current_assignment_id = str(
                submission.get("assignment_id", "")
            ).strip()

            current_student_id = str(
                submission.get("student_id", "")
            ).strip()

            if not current_submission_id:
                continue

            assignment = grading_assignment_map.get(
                current_assignment_id
            )

            # Only submissions belonging to this instructor's
            # assigned school are displayed.
            if not assignment:
                continue

            student_record = grading_student_map.get(
                current_student_id,
                {}
            )

            eligible_submissions.append({
                "row_number": row_number,
                "submission": submission,
                "assignment": assignment,
                "student": student_record
            })

        # --------------------------------------------------
        # SUMMARY
        # --------------------------------------------------

        pending_submissions = [
            item for item in eligible_submissions
            if str(
                item["submission"].get(
                    "submission_status", ""
                )
            ).strip().casefold() != "reviewed"
        ]

        reviewed_submissions = [
            item for item in eligible_submissions
            if str(
                item["submission"].get(
                    "submission_status", ""
                )
            ).strip().casefold() == "reviewed"
        ]

        metric1, metric2, metric3 = st.columns(3)

        with metric1:
            st.metric(
                "Total Submissions",
                len(eligible_submissions)
            )

        with metric2:
            st.metric(
                "Awaiting Review",
                len(pending_submissions)
            )

        with metric3:
            st.metric(
                "Reviewed",
                len(reviewed_submissions)
            )

        st.divider()

        # --------------------------------------------------
        # FILTER SUBMISSIONS
        # --------------------------------------------------

        grading_filter = st.selectbox(
            "Filter Submissions",
            [
                "All Submissions",
                "Awaiting Review",
                "Reviewed"
            ],
            key="instructor_grading_filter"
        )

        if grading_filter == "Awaiting Review":

            displayed_submissions = pending_submissions

        elif grading_filter == "Reviewed":

            displayed_submissions = reviewed_submissions

        else:

            displayed_submissions = eligible_submissions

        # Newest submissions first.
        displayed_submissions.sort(
            key=lambda item: str(
                item["submission"].get("submitted_at", "")
            ),
            reverse=True
        )

        # --------------------------------------------------
        # DISPLAY SUBMISSIONS
        # --------------------------------------------------

        if not displayed_submissions:

            st.info(
                "There are no submissions in this category yet."
            )

        else:

            for item in displayed_submissions:

                submission = item["submission"]
                assignment = item["assignment"]
                student_record = item["student"]

                submission_id = str(
                    submission.get("submission_id", "")
                ).strip()

                assignment_id = str(
                    submission.get("assignment_id", "")
                ).strip()

                student_id = str(
                    submission.get("student_id", "")
                ).strip()

                student_name = str(
                    student_record.get(
                        "name",
                        student_record.get(
                            "full_name",
                            "Unknown Student"
                        )
                    )
                ).strip()

                if not student_name:
                    student_name = "Unknown Student"

                assignment_title = str(
                    assignment.get(
                        "assignment_title",
                        "Untitled Assignment"
                    )
                ).strip()

                attempt_number = submission.get(
                    "attempt_number",
                    1
                )

                submission_status = str(
                    submission.get(
                        "submission_status",
                        "Submitted"
                    )
                ).strip()

                max_score = 0

                try:
                    max_score = float(
                        assignment.get("max_score", 0)
                    )
                except (TypeError, ValueError):
                    pass

                label = (
                    f"{student_name} | {assignment_title} "
                    f"| Attempt {attempt_number} "
                    f"| {submission_status}"
                )

                with st.expander(label):

                    # --------------------------------------
                    # SUBMISSION DETAILS
                    # --------------------------------------

                    st.markdown("**Student Information**")

                    col_a, col_b = st.columns(2)

                    with col_a:
                        st.write(f"**Name:** {student_name}")
                        st.caption(f"Student ID: {student_id}")

                    with col_b:
                        st.write(
                            f"**Assignment:** {assignment_title}"
                        )
                        st.caption(
                            f"Assignment ID: {assignment_id}"
                        )

                    st.caption(
                        f"Submission ID: {submission_id}"
                    )

                    st.caption(
                        f"Attempt: {attempt_number}"
                    )

                    st.caption(
                        f"Submitted: "
                        f"{submission.get('submitted_at', '')}"
                    )

                    st.caption(
                        f"Maximum academic score: {max_score:g}"
                        if max_score > 0
                        else "Maximum academic score is invalid."
                    )

                    st.divider()

                    # --------------------------------------
                    # SUBMITTED WORK
                    # --------------------------------------

                    st.markdown("**Submitted Work**")

                    submission_url = str(
                        submission.get(
                            "submission_url", ""
                        )
                    ).strip()

                    submission_notes = str(
                        submission.get(
                            "submission_notes", ""
                        )
                    ).strip()

                    if submission_url:

                        if submission_url.startswith(
                            ("https://", "http://")
                        ):
                            st.link_button(
                                "Open Submitted Work",
                                submission_url
                            )
                        else:
                            st.warning(
                                "The submitted URL is not a valid "
                                "HTTP or HTTPS link."
                            )

                    if submission_notes:

                        st.text_area(
                            "Student's Written Response / Notes",
                            value=submission_notes,
                            height=180,
                            disabled=True,
                            key=f"grading_notes_{submission_id}"
                        )

                    if not submission_url and not submission_notes:

                        st.warning(
                            "No submission URL or written response "
                            "was found for this record."
                        )

                    # --------------------------------------
                    # PREVIOUS GRADING INFORMATION
                    # --------------------------------------

                    existing_score = submission.get("score", "")

                    existing_feedback = str(
                        submission.get("feedback", "")
                    )

                    reviewer_id = str(
                        submission.get("reviewer_id", "")
                    ).strip()

                    reviewed_at = str(
                        submission.get("reviewed_at", "")
                    ).strip()

                    if submission_status.casefold() == "reviewed":

                        st.success("This submission has been reviewed.")

                        st.write(
                            f"**Recorded score:** "
                            f"{existing_score} / {max_score:g}"
                        )

                        if existing_feedback.strip():
                            st.write(
                                f"**Previous feedback:** "
                                f"{existing_feedback}"
                            )

                        st.caption(
                            f"Reviewed by: {reviewer_id or 'Not recorded'}"
                        )

                        st.caption(
                            f"Reviewed at: {reviewed_at or 'Not recorded'}"
                        )

                    st.divider()

                    # --------------------------------------
                    # GRADING FORM
                    # --------------------------------------

                    st.markdown("**Assess Submission**")

                    if max_score <= 0:

                        st.error(
                            "This assignment has an invalid maximum "
                            "score. Contact the Academy Manager."
                        )
                        continue

                    try:
                        default_score = float(existing_score)
                    except (TypeError, ValueError):
                        default_score = 0.0

                    default_score = min(
                        max(default_score, 0.0),
                        max_score
                    )

                    with st.form(
                        f"grading_form_{submission_id}"
                    ):

                        awarded_score = st.number_input(
                            f"Academic Score (out of {max_score:g})",
                            min_value=0.0,
                            max_value=float(max_score),
                            value=float(default_score),
                            step=0.5,
                            key=f"grading_score_{submission_id}"
                        )

                        instructor_feedback = st.text_area(
                            "Feedback to Student",
                            value=existing_feedback,
                            placeholder=(
                                "Provide constructive feedback on "
                                "the student's work, strengths and "
                                "areas for improvement."
                            ),
                            height=150,
                            key=f"grading_feedback_{submission_id}"
                        )

                        save_grade = st.form_submit_button(
                            "Save Grade & Feedback",
                            type="primary",
                            use_container_width=True
                        )

                    if save_grade:

                        try:
                            # ----------------------------------
                            # RECHECK SUBMISSION RECORD
                            # ----------------------------------

                            latest_submission_records = (
                                grading_submissions_sheet.get_all_records(
                                    default_blank=""
                                )
                            )

                            matching_submission_rows = [
                                index + 2
                                for index, record in enumerate(
                                    latest_submission_records
                                )
                                if str(
                                    record.get("submission_id", "")
                                ).strip() == submission_id
                                and str(
                                    record.get("assignment_id", "")
                                ).strip() == assignment_id
                            ]

                            if len(matching_submission_rows) != 1:

                                st.error(
                                    "Unable to identify one unique "
                                    "submission record. No grade was saved."
                                )
                                st.stop()

                            # ----------------------------------
                            # RECHECK ASSIGNMENT OWNERSHIP
                            # ----------------------------------

                            latest_assignment_records = (
                                grading_assignments_sheet.get_all_records(
                                    default_blank=""
                                )
                            )

                            matching_assignment_records = [
                                record
                                for record in latest_assignment_records
                                if str(
                                    record.get("assignment_id", "")
                                ).strip() == assignment_id
                                and str(
                                    record.get("school_id", "")
                                ).strip() == grading_school_id
                            ]

                            if len(matching_assignment_records) != 1:

                                st.error(
                                    "The assignment could not be "
                                    "verified for your school. "
                                    "No grade was saved."
                                )
                                st.stop()

                            latest_max_score = float(
                                matching_assignment_records[0].get(
                                    "max_score", 0
                                )
                            )

                            if (
                                latest_max_score <= 0
                                or awarded_score > latest_max_score
                            ):

                                st.error(
                                    "The awarded score exceeds the "
                                    "assignment's current maximum score."
                                )
                                st.stop()

                            # ----------------------------------
                            # SAVE GRADE TO EXISTING ROW
                            # ----------------------------------

                            grading_row = matching_submission_rows[0]

                            grading_header_map = {
                                header: index + 1
                                for index, header in enumerate(
                                    grading_submission_headers
                                )
                            }

                            now = datetime.now().astimezone().isoformat(
                                timespec="seconds"
                            )

                            grading_updates = {
                                "score": awarded_score,
                                "feedback": instructor_feedback.strip(),
                                "submission_status": "Reviewed",
                                "reviewer_id": staff_id,
                                "reviewed_at": now
                            }

                            for field, value in grading_updates.items():

                                grading_submissions_sheet.update_cell(
                                    grading_row,
                                    grading_header_map[field],
                                    value
                                )

                            st.success(
                                "Grade and feedback saved successfully."
                            )

                            st.rerun()

                        except Exception as e:

                            st.error(
                                "Unable to save the grade and feedback."
                            )

                            st.exception(e)

    except Exception as e:

        st.error(
            "Unable to load the Submissions & Grading workspace."
        )

        st.exception(e)

