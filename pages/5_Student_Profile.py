import streamlit as st
import pandas as pd

from datetime import date, datetime
from utils.data import load_students, load_logs
from utils.auth import require_student_login, logout_user
from utils.sheets import get_sheets


st.set_page_config(
    page_title="Student Profile",
    page_icon="👤",
    layout="wide",
)

# Authenticate before loading or displaying private records.
student_id = str(require_student_login()).strip()

st.title("👤 Student Profile")
st.caption(
    "Review your learner information, programme, "
    "attendance and engagement."
)

students = load_students()
logs = load_logs()

# Validate the student data structure.
student_columns = {
    "student_id",
    "name",
    "school",
    "cohort",
    "status",
    "programme_type",
}

log_columns = {
    "student_id",
    "event_id",
    "attended",
    "participated",
    "submitted",
    "created_at",
}

if not student_columns.issubset(students.columns):
    missing_columns = student_columns - set(students.columns)

    st.error(
        "The student sheet is missing required columns: "
        + ", ".join(sorted(missing_columns))
    )
    st.stop()

# Normalise IDs for matching.
students = students.copy()

students["student_id"] = (
    students["student_id"]
    .fillna("")
    .astype(str)
    .str.strip()
)

# Find the profile using the authenticated account's ID.
matches = students[
    students["student_id"].str.casefold()
    == student_id.casefold()
]

if len(matches) != 1:
    st.error(
        "Your student profile could not be verified. "
        "Please contact the Academy Manager."
    )
    st.stop()

student = matches.iloc[0]

# Format profile fields for display.
student_name = str(student["name"]).strip()
student_name = (
    student_name
    if student_name and student_name.lower() != "nan"
    else "Student"
)

def display_value(value, default="Not recorded"):
    """Return a readable value for a profile field."""
    if pd.isna(value):
        return default

    value = str(value).strip()

    if not value or value.casefold() in {"nan", "none", "nat"}:
        return default

    return value


def format_label(value, default="Not recorded"):
    """Convert values such as 'professional' to 'Professional'."""
    value = display_value(value, default)

    if value == default:
        return value

    return value.replace("_", " ").title()


student_status = format_label(student["status"])
programme_type = format_label(
    student["programme_type"],
    default="Not recorded",
)
student_category = format_label(student["category"])

school = display_value(student["school"])
cohort = display_value(student["cohort"])

st.subheader(f"Welcome, {student_name}")

# Student information.
st.divider()
st.subheader("👤 My Information")

col1, col2, col3 = st.columns(3)

col1.metric("Student ID", display_value(student["student_id"]))
col2.metric("School", school)
col3.metric("Cohort", cohort)

col4, col5, col6 = st.columns(3)

col4.metric("Student Status", student_status)
col5.metric("Programme Type", programme_type)
col6.metric("Student Category", student_category)



# ==================================================
# STUDENT LEARNING PROGRESS
# ==================================================

st.divider()
st.subheader("📚 My Learning Progress")

try:
    sheets = get_sheets()

    content_records = sheets["learning_content"].get_all_records(
        default_blank=""
    )

    progress_records = sheets[
        "lesson_progress"
    ].get_all_records(default_blank="")

    def learning_value(value):
        if pd.isna(value):
            return ""
        return str(value).strip()

    def learning_is_true(value):
        return learning_value(value).casefold() in {
            "true", "1", "yes", "active", "published"
        }

    def learning_date(value):
        value = learning_value(value)

        if not value:
            return None

        try:
            return datetime.fromisoformat(
                value.replace("Z", "+00:00")
            ).date()
        except ValueError:
            try:
                return date.fromisoformat(value[:10])
            except ValueError:
                return None

    # Get the student's verified programme information.
    # Get the student's verified programme information.
    student_school_id = learning_value(student.get("school_id"))
    student_programme = learning_value(
        student.get("programme_type")
    )

    # Index learning content belonging to this school and programme.
    today = date.today()
    assigned_content = {}

    for lesson in content_records:

        # Match the student's school.
        if (
            learning_value(lesson.get("school_id")).casefold()
            != student_school_id.casefold()
        ):
            continue

        # Match the student's programme.
        if (
            learning_value(lesson.get("programme_type")).casefold()
            != student_programme.casefold()
        ):
            continue

        # Only count published lessons.
        if not learning_is_true(lesson.get("is_published")):
            continue

        # Only count lessons with a YouTube video.
        if not learning_value(lesson.get("youtube_video_id")):
            continue

        # Respect the release date.
        release_date = learning_date(
            lesson.get("release_date")
        )

        if release_date and release_date > today:
            continue

        content_id = learning_value(
            lesson.get("content_id")
        )

        if content_id:
            assigned_content[content_id] = lesson

    # Retrieve this student's completed lessons.
    completed_content_ids = {
        learning_value(record.get("content_id"))
        for record in progress_records
        if (
            learning_value(record.get("student_id")).casefold()
            == student_id.casefold()
            and learning_value(record.get("status")).casefold()
            == "completed"
        )
    }

    # Count completion only among currently assigned lessons.
    total_lessons = len(assigned_content)

    completed_count = len(
        set(assigned_content.keys()) & completed_content_ids
    )

    remaining_count = total_lessons - completed_count

    progress_ratio = (
        completed_count / total_lessons
        if total_lessons else 0
    )

    if total_lessons == 0:

        st.info(
            "No published learning materials are currently "
            "available for your school and programme."
        )

    else:

        # Overall progress.
        progress_col1, progress_col2 = st.columns([1, 2])

        with progress_col1:
            st.metric(
                "Course Progress",
                f"{progress_ratio:.0%}"
            )

        with progress_col2:
            st.metric(
                "Lessons Completed",
                f"{completed_count} of {total_lessons}"
            )

        st.progress(progress_ratio)

        # Lesson counts.
        count_col1, count_col2 = st.columns(2)

        count_col1.metric(
            "Completed",
            completed_count
        )

        count_col2.metric(
            "Remaining",
            remaining_count
        )

        # Weekly breakdown.
        st.markdown("**Weekly Progress**")

        lessons_by_week = {}

        for content_id, lesson in assigned_content.items():

            week = learning_value(
                lesson.get("week")
            ) or "Other Lessons"

            lessons_by_week.setdefault(week, []).append(
                (content_id, lesson)
            )

        for week, lessons in lessons_by_week.items():

            week_completed = sum(
                1
                for content_id, lesson in lessons
                if content_id in completed_content_ids
            )

            week_total = len(lessons)

            week_ratio = (
                week_completed / week_total
                if week_total else 0
            )

            with st.expander(
                f"{week}: {week_completed}/{week_total} completed"
            ):

                st.progress(week_ratio)

                for content_id, lesson in lessons:

                    title = learning_value(
                        lesson.get("title")
                    )

                    if content_id in completed_content_ids:
                        st.markdown(f"✓ ~~{title}~~")
                    else:
                        st.markdown(f"○ {title}")

        if completed_count == total_lessons:
            st.success(
                "You have completed all currently assigned lessons!"
            )
        else:
            st.info(
                "Keep learning! Your progress is updated "
                "when you mark a lesson as completed."
            )

    if st.button(
        "📖 Continue Learning",
        key="profile_learning_centre",
        use_container_width=True
    ):
        st.switch_page("pages/13_Student Learning Centre.py")

except Exception:
    st.warning(
        "Your learning progress is temporarily unavailable. "
        "Please try again later."
    )




# ==================================================
# MY ASSIGNMENTS
# ==================================================

st.divider()
st.subheader("📝 My Assignments")

try:
    sheets = get_sheets()

    assignment_sheet = sheets["assignments"]
    submission_sheet = sheets["assignment_submissions"]

    assignment_records = assignment_sheet.get_all_records(
        default_blank=""
    )

    submission_records = submission_sheet.get_all_records(
        default_blank=""
    )

    def assignment_value(value):
        if pd.isna(value):
            return ""
        return str(value).strip()

    def assignment_date(value):
        value = assignment_value(value)

        if not value:
            return None

        try:
            return datetime.fromisoformat(
                value.replace("Z", "+00:00")
            ).date()
        except ValueError:
            try:
                return date.fromisoformat(value[:10])
            except ValueError:
                return None

    def normalise_submission_type(value):
        """
        Normalise submission formats saved by the Staff Profile.

        Supported values:
        url
        text
        notes
        text/notes
        url + notes
        """

        raw_value = assignment_value(value).casefold()

        normalised = (
            raw_value
            .replace(" ", "")
            .replace("/", "")
            .replace("+", "")
            .replace("_", "")
            .replace("-", "")
        )

        submission_type_map = {
            "url": "url",
            "text": "text",
            "notes": "notes",
            "textnotes": "text/notes",
            "urlnotes": "url+notes",
        }

        return submission_type_map.get(
            normalised,
            "",
        )

    def submission_type_label(value):
        labels = {
            "url": "URL",
            "text": "Written Response",
            "notes": "Notes",
            "text/notes": "Text / Notes",
            "url+notes": "URL + Notes",
        }

        return labels.get(value, "Unsupported format")

    # --------------------------------------------------
    # STUDENT DETAILS
    # --------------------------------------------------

    student_school_id = assignment_value(
        student.get("school_id")
    )

    student_programme = assignment_value(
        student.get("programme_type")
    )

    student_cohort = assignment_value(
        student.get("cohort")
    )

    today = date.today()

    # --------------------------------------------------
    # FILTER AVAILABLE ASSIGNMENTS
    # --------------------------------------------------

    available_assignments = []

    for assignment in assignment_records:

        assignment_status = assignment_value(
            assignment.get("status")
        ).casefold()

        if assignment_status != "published":
            continue

        assignment_school_id = assignment_value(
            assignment.get("school_id")
        )

        if (
            assignment_school_id.casefold()
            != student_school_id.casefold()
        ):
            continue

        assignment_programme = assignment_value(
            assignment.get("programme_type")
        )

        if (
            assignment_programme.casefold()
            != student_programme.casefold()
        ):
            continue

        target_cohort = assignment_value(
            assignment.get("cohort_id")
        )

        # Blank cohort_id means the assignment is
        # available to all cohorts in the programme.
        if target_cohort and (
            target_cohort.casefold()
            != student_cohort.casefold()
        ):
            continue

        available_assignments.append(assignment)

    # --------------------------------------------------
    # FILTER STUDENT SUBMISSIONS
    # --------------------------------------------------

    student_submissions = [
        record
        for record in submission_records
        if (
            assignment_value(
                record.get("student_id")
            ).casefold()
            == student_id.casefold()
            and assignment_value(
                record.get("submission_id")
            )
        )
    ]

    # --------------------------------------------------
    # DISPLAY ASSIGNMENTS
    # --------------------------------------------------

    if not available_assignments:

        st.info(
            "There are currently no published assignments "
            "available for your school and programme."
        )

    else:

        st.caption(
            "Complete your assignments and submit them before "
            "their respective deadlines. Each new submission "
            "is recorded as a separate attempt."
        )

        for assignment in available_assignments:

            assignment_id = assignment_value(
                assignment.get("assignment_id")
            )

            if not assignment_id:
                continue

            title = assignment_value(
                assignment.get("assignment_title")
            ) or "Untitled Assignment"

            instructions = assignment_value(
                assignment.get("instructions")
            )

            submission_type_raw = assignment_value(
                assignment.get("submission_type")
            )

            submission_type = normalise_submission_type(
                submission_type_raw
            )

            due_date = assignment_date(
                assignment.get("due_date")
            )

            max_score = assignment_value(
                assignment.get("max_score")
            )

            # --------------------------------------------------
            # GET THIS STUDENT'S ATTEMPTS
            # --------------------------------------------------

            assignment_attempts = [
                record
                for record in student_submissions
                if (
                    assignment_value(
                        record.get("assignment_id")
                    ).casefold()
                    == assignment_id.casefold()
                )
            ]

            assignment_attempts.sort(
                key=lambda record: (
                    assignment_value(
                        record.get("submitted_at")
                    )
                )
            )

            attempt_count = len(assignment_attempts)

            deadline_passed = (
                due_date is not None
                and due_date < today
            )

            # --------------------------------------------------
            # ASSIGNMENT DISPLAY
            # --------------------------------------------------

            with st.expander(
                f"📄 {title} "
                f"({'Submitted' if attempt_count else 'Not submitted'})",
                expanded=False,
            ):

                st.markdown(
                    instructions
                    if instructions
                    else "No additional instructions provided."
                )

                detail_col1, detail_col2 = st.columns(2)

                detail_col1.write(
                    f"**Submission type:** "
                    f"{submission_type_label(submission_type)}"
                )

                detail_col2.write(
                    f"**Maximum score:** "
                    f"{max_score or 'Not specified'}"
                )

                if due_date:

                    st.write(
                        f"**Due date:** "
                        f"{due_date.strftime('%d %b %Y')}"
                    )

                else:

                    st.write(
                        "**Due date:** No deadline specified"
                    )

                st.write(
                    f"**Your attempts:** {attempt_count}"
                )

                # --------------------------------------------------
                # SUBMISSION HISTORY
                # --------------------------------------------------

                if assignment_attempts:

                    st.markdown("**Submission History**")

                    history_rows = []

                    for attempt in assignment_attempts:

                        history_rows.append({
                            "Attempt": assignment_value(
                                attempt.get("attempt_number")
                            ) or "—",

                            "Submitted": assignment_value(
                                attempt.get("submitted_at")
                            ) or "—",

                            "Status": assignment_value(
                                attempt.get("submission_status")
                            ) or "Submitted",

                            "Score": assignment_value(
                                attempt.get("score")
                            ) or "Not graded",

                            "Feedback": assignment_value(
                                attempt.get("feedback")
                            ) or "No feedback yet",
                        })

                    st.dataframe(
                        pd.DataFrame(history_rows),
                        use_container_width=True,
                        hide_index=True,
                    )

                # --------------------------------------------------
                # SUBMISSION FORM
                # --------------------------------------------------

                if deadline_passed:

                    st.warning(
                        "The submission deadline has passed. "
                        "New submissions are no longer available."
                    )

                elif not submission_type:

                    st.warning(
                        f"The submission format saved for this "
                        f"assignment ({submission_type_raw or 'blank'}) "
                        "is not supported. Please contact your instructor."
                    )

                else:

                    with st.form(
                        key=f"submission_form_{assignment_id}"
                    ):

                        submission_url = ""
                        submission_notes = ""

                        # URL input.
                        if submission_type in {
                            "url",
                            "url+notes",
                        }:

                            submission_url = st.text_input(
                                "Submission URL",
                                placeholder=(
                                    "Paste your project or document link"
                                ),
                            )

                        # Written response / notes input.
                        if submission_type in {
                            "text",
                            "notes",
                            "text/notes",
                            "url+notes",
                        }:

                            submission_notes = st.text_area(
                                "Submission notes or written response",
                                placeholder=(
                                    "Enter your response or notes here"
                                ),
                            )

                        submit_assignment = st.form_submit_button(
                            "Submit Assignment",
                            use_container_width=True,
                        )

                        if submit_assignment:

                            # --------------------------------------------------
                            # VALIDATE SUBMISSION INPUTS
                            # --------------------------------------------------

                            if (
                                submission_type in {
                                    "url",
                                    "url+notes",
                                }
                                and not submission_url.strip()
                            ):

                                st.error(
                                    "Please provide your submission URL."
                                )

                            elif (
                                submission_type in {
                                    "text",
                                    "notes",
                                    "text/notes",
                                    "url+notes",
                                }
                                and not submission_notes.strip()
                            ):

                                st.error(
                                    "Please provide your written response or notes."
                                )

                            else:

                                # --------------------------------------------------
                                # RECHECK ASSIGNMENT STATUS
                                # --------------------------------------------------

                                current_assignments = (
                                    assignment_sheet.get_all_records(
                                        default_blank=""
                                    )
                                )

                                current_assignment = next(
                                    (
                                        item
                                        for item in current_assignments
                                        if assignment_value(
                                            item.get("assignment_id")
                                        ).casefold()
                                        == assignment_id.casefold()
                                    ),
                                    None,
                                )

                                if current_assignment is None:

                                    st.error(
                                        "This assignment could not be found."
                                    )

                                elif assignment_value(
                                    current_assignment.get("status")
                                ).casefold() != "published":

                                    st.error(
                                        "This assignment is no longer "
                                        "available for submission."
                                    )

                                else:

                                    current_due_date = assignment_date(
                                        current_assignment.get("due_date")
                                    )

                                    if (
                                        current_due_date
                                        and current_due_date < date.today()
                                    ):

                                        st.error(
                                            "The submission deadline has passed."
                                        )

                                    else:

                                        # --------------------------------------------------
                                        # GET LATEST SUBMISSION RECORDS
                                        # --------------------------------------------------

                                        latest_submissions = (
                                            submission_sheet.get_all_records(
                                                default_blank=""
                                            )
                                        )

                                        previous_attempts = [
                                            record
                                            for record in latest_submissions
                                            if (
                                                assignment_value(
                                                    record.get("assignment_id")
                                                ).casefold()
                                                == assignment_id.casefold()

                                                and assignment_value(
                                                    record.get("student_id")
                                                ).casefold()
                                                == student_id.casefold()

                                                and assignment_value(
                                                    record.get("submission_id")
                                                )
                                            )
                                        ]

                                        next_attempt = (
                                            len(previous_attempts) + 1
                                        )

                                        # --------------------------------------------------
                                        # CREATE NEW SUBMISSION
                                        # --------------------------------------------------

                                        import uuid

                                        submission_id = (
                                            "SUB-"
                                            + uuid.uuid4().hex[:12].upper()
                                        )

                                        submission_row = {
                                            "submission_id": submission_id,
                                            "assignment_id": assignment_id,
                                            "student_id": student_id,

                                            "submitted_at": (
                                                datetime.now().isoformat(
                                                    timespec="seconds"
                                                )
                                            ),

                                            "submission_url": (
                                                submission_url.strip()
                                            ),

                                            "submission_notes": (
                                                submission_notes.strip()
                                            ),

                                            "submission_status": "Submitted",
                                            "attempt_number": next_attempt,
                                            "score": "",
                                            "feedback": "",
                                            "reviewer_id": "",
                                            "reviewed_at": "",
                                        }

                                        # Use the actual worksheet headers
                                        # to preserve the correct column order.
                                        headers = submission_sheet.row_values(1)

                                        row_values = [
                                            submission_row.get(header, "")
                                            for header in headers
                                        ]

                                        submission_sheet.append_row(
                                            row_values,
                                            value_input_option="USER_ENTERED",
                                        )

                                        st.success(
                                            "Your assignment has been "
                                            f"submitted successfully. "
                                            f"This is attempt {next_attempt}."
                                        )

                                        st.rerun()

except Exception as e:

    st.error(
        "Your assignments are temporarily unavailable. "
        "Please try again later."
    )

    # Keep the technical error available during testing.
    st.caption(f"Technical detail: {e}")



except Exception as e:
    st.error(
        "Your assignments are temporarily unavailable. "
        "Please try again later."
    )




# ==================================================
# SOCIAL MEDIA ACTIVITIES
# ==================================================

st.divider()
st.subheader("📢 Social Media Activities")

st.write(
    "Share evidence of your learning journey by publishing "
    "relevant programme-related content on social media. "
    "Submitted posts will be assessed by fellow learners "
    "from your school and cohort."
)

st.info(
    "An approved post earns 10 engagement points. "
    "Points are awarded only after the review process is completed."
)

try:
    import uuid
    import random
    from datetime import timedelta

    sheets = get_sheets()

    social_media_sheet = sheets["social_media_activities"]
    peer_reviews_sheet = sheets["peer_reviews"]
    students_sheet = sheets["students"]

    # Current student's details
    current_student_id = str(student_id).strip()
    current_user_id = str(
        student.get("user_id", "")
    ).strip()
    current_student_name = str(student_name).strip()
    current_school_id = str(
        student.get("school_id", "")
    ).strip()
    current_cohort = str(
        student.get("cohort", "")
    ).strip()
    current_programme = str(
        student.get("programme_type", "")
    ).strip()

    # --------------------------------------------------
    # SUBMIT SOCIAL MEDIA ACTIVITY
    # --------------------------------------------------

    st.markdown("### Submit a Social Media Post")

    if not current_school_id or not current_cohort:
        st.warning(
            "Your school or cohort information is missing "
            "from your learner profile. Please contact the "
            "Academy Manager before submitting a post."
        )

    else:
        with st.form("social_media_submission_form"):

            activity_title = st.text_input(
                "Post title / description",
                placeholder="e.g. My Week 2 Data Analytics Learning Experience",
            )

            platform = st.selectbox(
                "Social media platform",
                [
                    "LinkedIn",
                    "Facebook",
                    "Instagram",
                    "X",
                    "TikTok",
                    "YouTube",
                    "Other",
                ],
            )

            post_url = st.text_input(
                "Link to your published post",
                placeholder="https://...",
            )

            submit_social_activity = st.form_submit_button(
                "Submit Post for Review",
                use_container_width=True,
            )

            if submit_social_activity:

                if not activity_title.strip():
                    st.error("Please provide a post title or description.")

                elif not post_url.strip():
                    st.error("Please provide the post URL.")

                elif not (
                    post_url.strip().startswith("https://")
                    or post_url.strip().startswith("http://")
                ):
                    st.error(
                        "Please enter a valid URL beginning with "
                        "http:// or https://."
                    )

                else:

                    # Check for an existing identical submission.
                    existing_activities = (
                        social_media_sheet.get_all_records(
                            default_blank=""
                        )
                    )

                    duplicate_submission = any(
                        (
                            str(
                                record.get("student_id", "")
                            ).strip().casefold()
                            == current_student_id.casefold()
                            and str(
                                record.get("post_url", "")
                            ).strip().rstrip("/").casefold()
                            == post_url.strip().rstrip("/").casefold()
                        )
                        for record in existing_activities
                    )

                    if duplicate_submission:
                        st.warning(
                            "You have already submitted this post URL. "
                            "Please submit a different post."
                        )

                    else:

                        # Load students for reviewer selection.
                        all_students = students_sheet.get_all_records(
                            default_blank=""
                        )

                        # Load existing peer reviews.
                        existing_reviews = (
                            peer_reviews_sheet.get_all_records(
                                default_blank=""
                            )
                        )

                        eligible_reviewers = []

                        for learner in all_students:

                            reviewer_id = str(
                                learner.get("student_id", "")
                            ).strip()

                            reviewer_school = str(
                                learner.get("school_id", "")
                            ).strip()

                            reviewer_cohort = str(
                                learner.get("cohort", "")
                            ).strip()

                            reviewer_status = str(
                                learner.get("status", "")
                            ).strip().casefold()

                            # Same school, same cohort, active,
                            # valid ID, and not the post owner.
                            if (
                                reviewer_id
                                and reviewer_id.casefold()
                                != current_student_id.casefold()
                                and reviewer_school
                                == current_school_id
                                and reviewer_cohort
                                == current_cohort
                                and reviewer_status == "active"
                            ):
                                eligible_reviewers.append(reviewer_id)

                        # Avoid assigning reviewers who have previously
                        # received a post from this student to review,
                        # where possible.
                        preferred_reviewers = [
                            reviewer_id
                            for reviewer_id in eligible_reviewers
                            if not any(
                                (
                                    str(
                                        review.get(
                                            "submitter_student_id", ""
                                        )
                                    ).strip().casefold()
                                    == reviewer_id.casefold()
                                    and str(
                                        review.get(
                                            "reviewer_student_id", ""
                                        )
                                    ).strip().casefold()
                                    == current_student_id.casefold()
                                )
                                for review in existing_reviews
                            )
                        ]

                        # Use reciprocal-avoidance candidates first.
                        # If there are not enough, use the full eligible
                        # pool rather than violating school/cohort rules.
                        if len(preferred_reviewers) >= 2:
                            reviewer_pool = preferred_reviewers
                        else:
                            reviewer_pool = eligible_reviewers

                        selected_reviewers = []

                        if len(reviewer_pool) >= 2:
                            selected_reviewers = random.sample(
                                reviewer_pool,
                                2,
                            )

                        activity_id = (
                            "SMA-" + uuid.uuid4().hex[:12].upper()
                        )

                        submitted_at = datetime.now()
                        submitted_at_text = submitted_at.isoformat(
                            timespec="seconds"
                        )

                        # If two reviewers are not available,
                        # leave the activity awaiting assignment.
                        review_status = (
                            "Assigned"
                            if len(selected_reviewers) == 2
                            else "Awaiting Assignment"
                        )

                        activity_record = {
                            "activity_id": activity_id,
                            "student_id": current_student_id,
                            "user_id": current_user_id,
                            "student_name": current_student_name,
                            "school_id": current_school_id,
                            "programme_type": current_programme,
                            "cohort_id": current_cohort,
                            "activity_title": activity_title.strip(),
                            "platform": platform,
                            "post_url": post_url.strip(),
                            "submitted_at": submitted_at_text,
                            "post_status": "Pending Review",
                            "review_status": review_status,
                            "reviewer_count": len(selected_reviewers),
                            "approved_at": "",
                            "post_points": 0,
                            "points_awarded_at": "",
                            "admin_notes": "",
                        }

                        activity_headers = (
                            social_media_sheet.row_values(1)
                        )

                        activity_row = [
                            activity_record.get(header, "")
                            for header in activity_headers
                        ]

                        # Save the social media activity.
                        social_media_sheet.append_row(
                            activity_row,
                            value_input_option="USER_ENTERED",
                        )

                        # Create two peer-review assignments.
                        if len(selected_reviewers) == 2:

                            review_deadline = (
                                submitted_at + timedelta(hours=72)
                            ).isoformat(timespec="seconds")

                            review_headers = (
                                peer_reviews_sheet.row_values(1)
                            )

                            for reviewer_id in selected_reviewers:

                                review_record = {
                                    "peer_review_id": (
                                        "PR-" + uuid.uuid4().hex[:12].upper()
                                    ),
                                    "activity_id": activity_id,
                                    "school_id": current_school_id,
                                    "submitter_student_id": current_student_id,
                                    "reviewer_student_id": reviewer_id,
                                    "assigned_at": submitted_at_text,
                                    "review_deadline": review_deadline,
                                    "link_accessible": "",
                                    "activity_relevance": "",
                                    "participation_evidence": "",
                                    "requirement_compliance": "",
                                    "appropriate_content": "",
                                    "reviewer_comment": "",
                                    "review_status": "Pending",
                                    "submitted_at": "",
                                    "points_awarded": 0,
                                }

                                review_row = [
                                    review_record.get(header, "")
                                    for header in review_headers
                                ]

                                peer_reviews_sheet.append_row(
                                    review_row,
                                    value_input_option="USER_ENTERED",
                                )

                        st.success(
                            "Your social media post has been submitted."
                        )

                        if len(selected_reviewers) == 2:
                            st.success(
                                "Two eligible reviewers from your "
                                "school and cohort have been assigned."
                            )
                        else:
                            st.warning(
                                "Your post is saved, but two eligible "
                                "reviewers are not currently available "
                                "in your school and cohort. It will "
                                "remain Awaiting Assignment."
                            )

                        st.rerun()

    # --------------------------------------------------
    # MY SOCIAL MEDIA SUBMISSIONS
    # --------------------------------------------------

    st.markdown("### My Submitted Posts")

    social_records = social_media_sheet.get_all_records(
        default_blank=""
    )

    my_social_records = [
        record
        for record in social_records
        if (
            str(record.get("student_id", "")).strip().casefold()
            == current_student_id.casefold()
        )
    ]

    if not my_social_records:

        st.info(
            "You have not submitted any social media posts yet."
        )

    else:

        my_social_records = sorted(
            my_social_records,
            key=lambda record: str(
                record.get("submitted_at", "")
            ),
            reverse=True,
        )

        social_display = []

        for record in my_social_records:

            social_display.append({
                "Post": record.get("activity_title", ""),
                "Platform": record.get("platform", ""),
                "Submitted": record.get("submitted_at", ""),
                "Post Status": record.get("post_status", ""),
                "Review Status": record.get("review_status", ""),
                "Reviewers": record.get("reviewer_count", 0),
                "Points": record.get("post_points", 0),
                "Post Link": record.get("post_url", ""),
            })

        st.dataframe(
            pd.DataFrame(social_display),
            width="stretch",
            hide_index=True,
        )

except Exception as e:
    st.error(
        "The social media activity service is temporarily "
        "unavailable. Please try again later."
    )
    st.caption(f"Technical detail: {e}")




# ==================================================
# CERTIFIED LEARNER APPLICATION
# ==================================================

st.divider()
st.subheader("🎓 Certified Learner Application")

st.write(
    "Audit learners who wish to receive Certified Learner "
    "status can apply by paying the certification fee."
)

st.markdown(
    """
    **Certification payment details**

    - **Account name:** Sodbridge Ltd
    - **Bank:** Fidelity Bank
    - **Account number:** 5601392540
    - **Amount:** ₦20,000
    """
)

st.info(
    "Certified learners who meet the required overall performance "
    "threshold of at least 70% may qualify for either a 70% refund "
    "(₦14,000) or a ₦20,000 tuition credit towards the Advanced "
    "Professional Programme. These benefits are alternatives, "
    "not cumulative. Full eligibility and verification details "
    "will be explained during orientation."
)

try:
    sheets = get_sheets()

    certification_sheet = sheets[
        "certified_learner_applications"
    ]

    certification_records = (
        certification_sheet.get_all_records(
            default_blank=""
        )
    )

    current_category = str(
        student.get("category", "")
    ).strip()

    current_category_normalised = (
        current_category.casefold()
    )

    student_applications = [
        record
        for record in certification_records
        if (
            str(record.get("student_id", "")).strip().casefold()
            == student_id.casefold()
        )
    ]

    # Check for an existing pending or approved application.
    active_applications = [
        record
        for record in student_applications
        if (
            str(
                record.get("application_status", "")
            ).strip().casefold()
            in {"pending review", "approved"}
        )
    ]

    if current_category_normalised == "certified":

        st.success(
            "Your learner account is already registered as Certified."
        )

    elif current_category_normalised != "audit":

        st.info(
            "The Certified Learner application is currently "
            "available to Audit learners."
        )

    elif active_applications:

        latest_application = active_applications[-1]

        application_status = str(
            latest_application.get("application_status", "")
        ).strip()

        verification_status = str(
            latest_application.get(
                "payment_verification_status", ""
            )
        ).strip()

        st.info(
            f"Your certification application is currently "
            f"**{application_status}**."
        )

        st.write(
            f"**Payment verification:** "
            f"{verification_status or 'Pending'}"
        )

        st.caption(
            "Please wait for the Academy Manager to verify "
            "your payment and review your application."
        )

    else:

        with st.form("certified_learner_application_form"):

            amount_paid = st.number_input(
                "Amount paid (₦)",
                min_value=0,
                value=20000,
                step=1000,
            )

            payment_reference = st.text_input(
                "Payment reference / transaction ID",
                placeholder="Enter your bank transaction reference",
            )

            payment_date = st.date_input(
                "Date of payment",
                value=date.today(),
            )

            payer_name = st.text_input(
                "Name of person who made the payment",
                placeholder="Enter the account holder's name",
            )

            submit_application = st.form_submit_button(
                "Submit Certification Application",
                use_container_width=True,
            )

            if submit_application:

                if amount_paid != 20000:
                    st.error(
                        "The certification fee must be exactly ₦20,000."
                    )

                elif not payment_reference.strip():
                    st.error(
                        "Please enter your payment reference."
                    )

                elif not payer_name.strip():
                    st.error(
                        "Please enter the name of the person "
                        "who made the payment."
                    )

                else:

                    # Recheck for an existing pending or approved
                    # application before accepting another one.
                    latest_records = (
                        certification_sheet.get_all_records(
                            default_blank=""
                        )
                    )

                    existing_active = any(
                        (
                            str(
                                record.get("student_id", "")
                            ).strip().casefold()
                            == student_id.casefold()
                            and str(
                                record.get("application_status", "")
                            ).strip().casefold()
                            in {"pending review", "approved"}
                        )
                        for record in latest_records
                    )

                    if existing_active:

                        st.warning(
                            "You already have a pending or approved "
                            "certification application."
                        )

                    else:

                        import uuid

                        application_id = (
                            "CLA-" + uuid.uuid4().hex[:12].upper()
                        )

                        application_row = {
                            "application_id": application_id,
                            "student_id": student_id,
                            "user_id": str(
                                student.get("user_id", "")
                            ).strip(),
                            "student_name": student_name,
                            "school_id": str(
                                student.get("school_id", "")
                            ).strip(),
                            "programme_type": str(
                                student.get("programme_type", "")
                            ).strip(),
                            "current_category": current_category,
                            "requested_category": "Certified",
                            "amount_paid": amount_paid,
                            "payment_reference": payment_reference.strip(),
                            "payment_date": payment_date.isoformat(),
                            "payer_name": payer_name.strip(),
                            "application_status": "Pending Review",
                            "payment_verification_status": "Pending",
                            "submitted_at": datetime.now().isoformat(
                                timespec="seconds"
                            ),
                            "verified_by": "",
                            "verified_at": "",
                            "reviewed_by": "",
                            "reviewed_at": "",
                            "admin_notes": "",
                        }

                        headers = certification_sheet.row_values(1)

                        row_values = [
                            application_row.get(header, "")
                            for header in headers
                        ]

                        certification_sheet.append_row(
                            row_values,
                            value_input_option="USER_ENTERED",
                        )

                        st.success(
                            "Your certification application has been "
                            "submitted. Your payment will be manually "
                            "verified before your application is approved."
                        )

                        st.rerun()

except Exception:
    st.error(
        "The Certified Learner application service is temporarily "
        "unavailable. Please try again later."
    )




# Account Logout section
st.divider()
st.subheader("Account")

if st.button(
    "🚪 Logout",
    key="student_logout",
    use_container_width=True,
):
    logout_user()
    st.switch_page("pages/0_Login.py")


# Load and validate activity data.
if logs.empty:
    st.divider()
    st.info(
        "Your profile is registered, but no activity "
        "records have been recorded yet."
    )
    st.stop()

if not log_columns.issubset(logs.columns):
    missing_columns = log_columns - set(logs.columns)

    st.error(
        "The logs sheet is missing required columns: "
        + ", ".join(sorted(missing_columns))
    )
    st.stop()

logs = logs.copy()

logs["student_id"] = (
    logs["student_id"]
    .fillna("")
    .astype(str)
    .str.strip()
)

# Filter activity strictly to the authenticated student.
student_logs = logs[
    logs["student_id"].str.casefold()
    == student_id.casefold()
].copy()

if student_logs.empty:
    st.divider()
    st.info(
        "Your profile is registered, but no activity "
        "records have been recorded yet."
    )
    st.stop()

# Convert metric fields safely.
for column in ["attended", "participated", "submitted"]:
    student_logs[column] = pd.to_numeric(
        student_logs[column],
        errors="coerce",
    )

# Use records with known attendance and participation values.
valid_sessions = student_logs.dropna(
    subset=["attended", "participated"]
).copy()

# Core metrics.
st.divider()
st.subheader("📊 Core Metrics")

if valid_sessions.empty:
    st.warning(
        "Attendance and participation data is not available "
        "for calculating engagement metrics."
    )
else:
    total_sessions = len(valid_sessions)

    attendance_count = int(
        valid_sessions["attended"].eq(1).sum()
    )

    participation_count = int(
        valid_sessions["participated"].eq(1).sum()
    )

    attendance_rate = (
        valid_sessions["attended"].eq(1).mean()
    )

    participation_rate = (
        valid_sessions["participated"].eq(1).mean()
    )

    engagement_score = (
        attendance_rate * 0.6
        + participation_rate * 0.4
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Recorded Sessions",
        total_sessions,
    )

    col2.metric(
        "Attendance Rate",
        f"{attendance_rate:.0%}",
        help="Share of recorded sessions marked as attended.",
    )

    col3.metric(
        "Participation Rate",
        f"{participation_rate:.0%}",
        help="Share of recorded sessions marked as participated.",
    )

    st.metric(
        "Engagement Score",
        f"{engagement_score:.0%}",
        help=(
            "Calculated as 60% attendance rate "
            "plus 40% participation rate."
        ),
    )

    # Engagement status.
    st.subheader("📌 Engagement Status")

    if engagement_score >= 0.75:
        st.success("High recorded engagement")
    elif engagement_score >= 0.50:
        st.warning("Moderate recorded engagement")
    else:
        st.error("Low recorded engagement")

    st.caption(
        "This status summarises recorded attendance and "
        "participation only. It is not a prediction of "
        "academic performance or learner dropout."
    )

# Activity breakdown.
st.divider()
st.subheader("📅 My Activity Breakdown")

display_columns = [
    "event_id",
    "attended",
    "participated",
    "submitted",
    "created_at",
]

activity = student_logs[display_columns].copy()

for column in ["attended", "participated", "submitted"]:
    activity[column] = activity[column].map({
        1: "Yes",
        0: "No",
    }).fillna("Not recorded")

st.dataframe(
    activity,
    width="stretch",
    hide_index=True
)

# Engagement trend.
st.divider()
st.subheader("📈 Engagement Trend")

trend = student_logs.copy()

trend["created_at"] = pd.to_datetime(
    trend["created_at"],
    errors="coerce",
)

trend = trend.dropna(
    subset=["created_at"]
).sort_values("created_at")

if not trend.empty:
    trend["attended"] = pd.to_numeric(
        trend["attended"],
        errors="coerce",
    )

    trend["participated"] = pd.to_numeric(
        trend["participated"],
        errors="coerce",
    )

    trend["engagement_score"] = (
        trend["attended"] * 0.6
        + trend["participated"] * 0.4
    )

    trend = trend.dropna(
        subset=["engagement_score"]
    )

    if not trend.empty:
        chart_data = trend.set_index("created_at")[
            ["engagement_score"]
        ]

        st.line_chart(chart_data)
    else:
        st.info(
            "There is not enough valid data to plot a trend."
        )
else:
    st.info(
        "No valid activity timestamps are available."
    )
