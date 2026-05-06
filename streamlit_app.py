import streamlit as st

from enrollment_starter import (
    CURRENT_STUDENT,
    create_tables,
    seed_sample_data,
    get_available_course_keys,
    get_student_enrollments,
    get_student_enrollment_history,
    enroll_with_key,
    export_database_snapshot,
    get_student_summary,
    soft_unenroll_student,
)


def initialize_database() -> None:
    create_tables()
    seed_sample_data()


def render_sidebar() -> None:
    st.sidebar.header("Student profile")
    st.sidebar.write(f"**Name:** {CURRENT_STUDENT['name']}")
    st.sidebar.write(f"**Email:** {CURRENT_STUDENT['email']}")
    st.sidebar.write(f"**User ID:** {CURRENT_STUDENT['user_id']}")

    if st.sidebar.button("Export database snapshot"):
        export_database_snapshot()
        st.sidebar.success("Snapshot exported to student_enrollment_snapshot.json")


def render_current_enrollments(user_id: str) -> None:
    st.subheader("Current enrolled classes")
    enrollments = get_student_enrollments(user_id)
    if not enrollments:
        st.info("No active enrollments yet.")
        return

    for record in enrollments:
        with st.expander(record["course_id"]):
            st.write(f"**Course:** {record['course_name']}")
            st.write(f"**Instructor:** {record['instructor']}")
            st.write(f"**Enrolled at:** {record['enrolled_at']}")
            if st.button(f"Unenroll from {record['course_id']}", key=record['enrollment_id']):
                if soft_unenroll_student(user_id, record["course_id"]):
                    st.success("Student unenrolled.")
                else:
                    st.error("Could not unenroll. Try again.")


def render_enrollment_form(user_id: str, email: str) -> None:
    st.subheader("Enroll with a course key")
    key = st.text_input("Enrollment key", value="", placeholder="e.g. WEB220-SPRING")
    if st.button("Enroll"):
        if not key.strip():
            st.warning("Please enter a course enrollment key.")
            return

        result = enroll_with_key(user_id, email, key)
        if result:
            st.success(f"Enrolled in {result['course_id']}")
        else:
            st.error("Invalid enrollment key or enrollment failed.")


def main() -> None:
    st.set_page_config(page_title="Enrollment Manager", layout="wide")
    initialize_database()

    st.title("AI-Assisted Coding Project: Enrollment Manager")
    st.write("A demo Streamlit UI for course enrollment using a local SQLite database.")

    render_sidebar()

    col1, col2 = st.columns([2, 1])
    with col1:
        render_current_enrollments(CURRENT_STUDENT["user_id"])
        st.markdown("---")
        st.subheader("Enrollment history")
        st.dataframe(get_student_enrollment_history(CURRENT_STUDENT["user_id"]))

    with col2:
        render_enrollment_form(CURRENT_STUDENT["user_id"], CURRENT_STUDENT["email"])
        st.markdown("---")
        st.subheader("Available course keys")
        st.dataframe(get_available_course_keys())
        st.markdown("---")
        st.write(get_student_summary(CURRENT_STUDENT["user_id"]))


if __name__ == "__main__":
    main()
