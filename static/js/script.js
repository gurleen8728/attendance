// ================================
// AI Attendance System JavaScript
// ================================


// Show Current Date & Time
function updateDateTime() {

    const now = new Date();

    const date = now.toLocaleDateString();

    const time = now.toLocaleTimeString();

    const datetimeElement =
        document.getElementById("datetime");

    if (datetimeElement) {

        datetimeElement.innerHTML =
            date + " | " + time;
    }
}

// Update every second
setInterval(updateDateTime, 1000);


// ================================
// Success Message
// ================================

function showSuccess(message) {

    alert(message);
}


// ================================
// Confirm Delete
// ================================

function confirmDelete(studentName) {

    return confirm(
        "Are you sure you want to delete " +
        studentName +
        " ?"
    );
}


// ================================
// Image Preview
// ================================

function previewImage(event) {

    const image =
        document.getElementById("preview");

    image.src =
        URL.createObjectURL(event.target.files[0]);

    image.style.display = "block";
}


// ================================
// Form Validation
// ================================

function validateForm() {

    const name =
        document.forms["registerForm"]["name"].value;

    const studentId =
        document.forms["registerForm"]["student_code"].value;

    const department =
        document.forms["registerForm"]["department"].value;

    if (
        name === "" ||
        studentId === "" ||
        department === ""
    ) {

        alert("Please fill all fields");

        return false;
    }

    return true;
}


// ================================
// Search Students
// ================================

function searchStudent() {

    let input =
        document.getElementById("searchInput");

    let filter =
        input.value.toUpperCase();

    let table =
        document.getElementById("studentTable");

    let tr =
        table.getElementsByTagName("tr");

    for (let i = 0; i < tr.length; i++) {

        let td =
            tr[i].getElementsByTagName("td")[0];

        if (td) {

            let txtValue =
                td.textContent || td.innerText;

            if (
                txtValue.toUpperCase().indexOf(filter)
                > -1
            ) {

                tr[i].style.display = "";

            } else {

                tr[i].style.display = "none";
            }
        }
    }
}


// ================================
// Attendance Status Animation
// ================================

function attendanceMarked() {

    const status =
        document.getElementById("attendance-status");

    if (status) {

        status.innerHTML =
            "✅ Attendance Marked Successfully";

        status.classList.add("text-success");

        setTimeout(() => {

            status.innerHTML = "";

        }, 3000);
    }
}


// ================================
// Camera Start Placeholder
// ================================

function startCamera() {

    alert(
        "Camera will start using OpenCV backend."
    );
}


// ================================
// Dark Mode Toggle
// ================================

function toggleDarkMode() {

    document.body.classList.toggle("bg-dark");

    document.body.classList.toggle("text-white");
}


// ================================
// Page Loaded
// ================================

window.onload = function () {

    updateDateTime();

    console.log(
        "AI Attendance System Loaded"
    );
};