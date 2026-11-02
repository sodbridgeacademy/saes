
import streamlit as st
from datetime import datetime, date, timezone
from utils.sheets import get_sheets
from uuid import uuid4


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Learning Centre | SAES",
    page_icon="📚",
    layout="wide",
)


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def clean(value):
    return str(value or "").strip()


def is_true(value):
    return clean(value).casefold() in {
        "true", "1", "yes", "active", "published"
    }


def parse_release_date(value):
    """Return a date from a Google Sheets date value."""
    value = clean(value)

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


def normalise(value):
    return clean(value).casefold()


# ==================================================
# STUDENT ACCESS CONTROL
# ==================================================

if not st.session_state.get("user_authenticated"):
    st.error("Please log in to access the Learning Centre.")
    st.stop()

user_role = normalise(
    st.session_state.get("user_role")
)

if user_role not in {"student", "learner"}:
    st.error("The Learning Centre is available to students only.")
    st.stop()

user_id = clean(st.session_state.get("user_id"))

if not user_id:
    st.error("Your account session could not be verified.")
    st.stop()


# ==================================================
# LOAD STUDENT PROFILE
# ==================================================

try:
    sheets = get_sheets()

    students_sheet = sheets["students"]

    student_records = students_sheet.get_all_records(
        default_blank=""
    )

    matching_students = [
        student
        for student in student_records
        if clean(student.get("user_id")) == user_id
    ]

    if len(matching_students) != 1:
        st.error(
            "Your student profile could not be verified. "
            "Please contact the Academy Manager."
        )
        st.stop()

    student = matching_students[0]

    student_id = clean(student.get("student_id"))
    student_name = clean(student.get("name"))
    school_id = clean(student.get("school"))
    programme_type = clean(student.get("programme_type"))
    cohort_code = clean(student.get("cohort"))


    if not all([
        student_id,
        school_id,
        programme_type,
        cohort_code,
    ]):
        st.error(
            "Your student profile is incomplete. "
            "Please contact the Academy Manager."
        )
        st.stop()

    # Keep the verified student ID available to other pages.
    st.session_state["student_id"] = student_id
    st.session_state["student_authenticated"] = True

except Exception:
    st.error(
        "We could not retrieve your student profile. "
        "Please try again later."
    )
    st.stop()


# ==================================================
# LOAD LEARNING CONTENT AND ASSIGNMENTS
# ==================================================

try:
    content_sheet = sheets["learning_content"]
    learning_assignments_sheet = sheets["learning_assignments"]

    content_records = content_sheet.get_all_records(
        default_blank=""
    )

    learning_assignment_records = (
        learning_assignments_sheet.get_all_records(
            default_blank=""
        )
    )

    progress_sheet = sheets["lesson_progress"]

    progress_records = progress_sheet.get_all_records(
        default_blank=""
    )

except KeyError as exc:
    st.error(
        f"Required Learning Centre worksheet is missing: {exc}"
    )
    st.stop()

except Exception:
    st.error(
        "We could not load the learning materials. "
        "Please try again later."
    )
    st.stop()


# ==================================================
# MATCH STUDENT TO ASSIGNED CONTENT
# ==================================================

content_by_id = {
    clean(item.get("content_id")): item
    for item in content_records
    if clean(item.get("content_id"))
}

today = date.today()
accessible_lessons = []

for assignment in learning_assignment_records:

    if not is_true(assignment.get("is_active")):
        continue

    # Match the student's school.
    if normalise(assignment.get("school_id")) != normalise(school_id):
        continue

    # Match the student's programme.
    if normalise(assignment.get("programme_type")) != normalise(
        programme_type
    ):
        continue

    # The students sheet stores cohort_code in its cohort column.
    # Support the old learning_assignments header temporarily.
    assigned_cohort = clean(
        assignment.get("cohort_code")
        or assignment.get("cohort")
    )

    if normalise(assigned_cohort) != normalise(cohort_code):
        continue

    content_id = clean(assignment.get("content_id"))
    lesson = content_by_id.get(content_id)

    if not lesson:
        continue

    if not is_true(lesson.get("is_published")):
        continue

    release_date = parse_release_date(
        lesson.get("release_date")
    )

    # If a release date is supplied, wait until that date.
    if release_date and release_date > today:
        continue

    # Only show lessons with a YouTube video ID.
    if not clean(lesson.get("youtube_video_id")):
        continue

    accessible_lessons.append(lesson)


# ==================================================
# REMOVE DUPLICATES AND SORT LESSONS
# ==================================================

unique_lessons = {}

for lesson in accessible_lessons:
    content_id = clean(lesson.get("content_id"))
    unique_lessons[content_id] = lesson

accessible_lessons = list(unique_lessons.values())

accessible_lessons.sort(
    key=lambda item: (
        clean(item.get("week")).casefold(),
        int(item.get("sequence") or 0)
        if clean(item.get("sequence")).isdigit()
        else 0,
    )
)


# ==================================================
# LOAD STUDENT'S COMPLETION STATUS
# ==================================================

completed_content_ids = {
    clean(record.get("content_id"))
    for record in progress_records
    if clean(record.get("student_id")) == student_id
    and normalise(record.get("status")) == "completed"
}

total_lessons = len(accessible_lessons)

completed_count = sum(
    1
    for lesson in accessible_lessons
    if clean(lesson.get("content_id")) in completed_content_ids
)

progress_percentage = (
    completed_count / total_lessons
    if total_lessons else 0
)

# ==================================================
# LEARNING CENTRE INTERFACE
# ==================================================

def move_lesson(index_key, direction, total_lessons):
    """Move to the previous or next lesson within the selected week."""
    current_index = st.session_state.get(index_key, 0)

    st.session_state[index_key] = max(
        0,
        min(current_index + direction, total_lessons - 1)
    )


st.title("📚 Learning Centre")

st.write(
    f"Welcome, **{student_name or 'Student'}**. "
    "Continue learning through your assigned course materials."
)

st.caption(f"{programme_type} | {cohort_code}")

st.divider()

if not accessible_lessons:

    st.info(
        "There are no published lessons available for your "
        "school, programme and cohort yet. Please check again later."
    )

else:

    # Group lessons by week.
    lessons_by_week = {}

    for lesson in accessible_lessons:
        week = clean(lesson.get("week")) or "Other Lessons"
        lessons_by_week.setdefault(week, []).append(lesson)

    weeks = list(lessons_by_week.keys())

        # ==================================================
    # WEEKLY PROGRESS OVERVIEW
    # ==================================================

    st.subheader("Your Course Overview")

    for week, week_items in lessons_by_week.items():

        week_completed = sum(
            1
            for lesson in week_items
            if clean(lesson.get("content_id")) in completed_content_ids
        )

        week_total = len(week_items)

        week_percentage = (
            week_completed / week_total
            if week_total else 0
        )

        with st.expander(
            f"{week} — {week_completed}/{week_total} lessons completed",
            expanded=False
        ):

            st.progress(week_percentage)

            for lesson in week_items:

                lesson_id = clean(lesson.get("content_id"))
                lesson_title = clean(lesson.get("title"))

                if lesson_id in completed_content_ids:
                    st.markdown(f"✓ ~~{lesson_title}~~")
                else:
                    st.markdown(f"○ {lesson_title}")

    st.divider()

    st.subheader("Your Learning Progress")

    st.progress(progress_percentage)

    st.caption(
        f"{completed_count} of {total_lessons} lessons completed "
        f"({progress_percentage:.0%})"
    )

    st.divider()

    # Select a week.
    selected_week = st.selectbox(
        "Choose a week",
        options=weeks,
        format_func=lambda week: (
            f"{week} "
            f"({sum(
                1 for lesson in lessons_by_week[week]
                if clean(lesson.get('content_id')) in completed_content_ids
            )}/{len(lessons_by_week[week])} completed)"
        ),
        key="learning_selected_week"
    )
   
    week_lessons = lessons_by_week[selected_week]

    # Keep a separate lesson position for each week.
    index_key = f"learning_lesson_index_{selected_week}"

    if index_key not in st.session_state:
        st.session_state[index_key] = 0

    # Keep the saved index within the available lesson range.
    st.session_state[index_key] = max(
        0,
        min(
            st.session_state[index_key],
            len(week_lessons) - 1
        )
    )

    # Select an individual lesson.
    selected_index = st.selectbox(
        "Choose a lesson",
        options=list(range(len(week_lessons))),
        format_func=lambda i: (
            f"{'✓' if clean(week_lessons[i].get('content_id')) in completed_content_ids else '○'} "
            f"{i + 1}. {clean(week_lessons[i].get('title'))}"
        ),
        key=index_key
    )

    selected_lesson = week_lessons[selected_index]

    selected_content_id = clean(
        selected_lesson.get("content_id")
    )

    st.divider()

    if selected_content_id in completed_content_ids:

        st.success("✓ You have completed this lesson.")

    else:

        if st.button(
            "✓ Mark as Completed",
            key=f"complete_{selected_content_id}",
            use_container_width=True
        ):

            try:
                now = datetime.now(timezone.utc).isoformat(
                    timespec="seconds"
                )

                existing_row = None
                existing_record = None

                # Find an existing progress record.
                for row_number, record in enumerate(
                    progress_records,
                    start=2
                ):

                    if (
                        clean(record.get("student_id")) == student_id
                        and clean(record.get("content_id"))
                        == selected_content_id
                    ):
                        existing_row = row_number
                        existing_record = record
                        break

                if existing_row:

                    # Update the existing record.
                    progress_sheet.update_cell(
                        existing_row, 5, "completed"
                    )

                    if not clean(existing_record.get("started_at")):
                        progress_sheet.update_cell(
                            existing_row, 6, now
                        )

                    progress_sheet.update_cell(
                        existing_row, 7, now
                    )

                    progress_sheet.update_cell(
                        existing_row, 8, now
                    )

                else:

                    # Create a new progress record.
                    progress_id = (
                        f"LP-{uuid4().hex[:12].upper()}"
                    )

                    progress_sheet.append_row(
                        [
                            progress_id,
                            student_id,
                            user_id,
                            selected_content_id,
                            "completed",
                            now,
                            now,
                            now,
                        ],
                        value_input_option="USER_ENTERED"
                    )

                st.success("Your lesson progress has been saved!")

                st.rerun()

            except Exception as exc:

                st.error(
                    "We could not save your lesson progress. "
                    "Please try again."
                )

                st.exception(exc)

    st.divider()

    # Lesson information.
    st.subheader(clean(selected_lesson.get("title")))

    st.caption(
        f"{selected_week} · "
        f"Lesson {selected_index + 1} of {len(week_lessons)}"
    )

    description = clean(selected_lesson.get("description"))

    if description:
        st.write(description)

    # Display the selected YouTube video.
    video_id = clean(selected_lesson.get("youtube_video_id"))

    if "youtube.com/watch?v=" in video_id:
        video_id = video_id.split("v=")[1].split("&")[0]

    elif "youtu.be/" in video_id:
        video_id = video_id.split("youtu.be/")[1].split("?")[0]

    st.video(
        f"https://www.youtube.com/watch?v={video_id}"
    )

    duration = clean(selected_lesson.get("duration_minutes"))

    if duration:
        st.caption(f"Duration: {duration} minutes")

    st.divider()

    # Previous and Next navigation.
    previous_col, progress_col, next_col = st.columns(
        [1, 2, 1]
    )

    with previous_col:
        st.button(
            "← Previous",
            key=f"previous_{selected_week}",
            disabled=(selected_index == 0),
            on_click=move_lesson,
            args=(index_key, -1, len(week_lessons)),
            use_container_width=True
        )

    with progress_col:
        st.progress(
            (selected_index + 1) / len(week_lessons)
        )

        st.caption(
            f"Lesson {selected_index + 1} of {len(week_lessons)}"
        )

    with next_col:
        st.button(
            "Next Lesson →",
            key=f"next_{selected_week}",
            disabled=(selected_index == len(week_lessons) - 1),
            on_click=move_lesson,
            args=(index_key, 1, len(week_lessons)),
            use_container_width=True
        )

    if selected_index == len(week_lessons) - 1:
        st.success(
            "You've reached the last lesson in this week. "
            "Select another week above when it is available."
        )

st.divider()

st.caption(
    "Sodbridge Academy Engagement System (SAES) "
    "| Learning Centre"
)
