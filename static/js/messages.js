(() => {
  const library = {
    greeting: ["Another day, another academic side quest.", "Your semester is loading. Please remain calm.", "You’re still here. That’s character development.", "Welcome back. The deadlines missed you."],
    task_completed: ["Task completed. One less academic demon.", "Deadline defeated. +100 survival points.", "Absolute cinema. You actually finished it.", "Academic weapon detected."],
    task_overdue: ["404: Motivation Not Found.", "The deadline has left the chat.", "This assignment is now part of history.", "Your future self is requesting a meeting."],
    empty_tasks: ["No tasks found. Suspiciously peaceful.", "Nothing on the list. Enjoy this rare moment.", "Your task board is taking a well-earned nap."],
    empty_subjects: ["Your academic universe is currently empty.", "No subjects yet. A clean slate, technically."],
    empty_examinations: ["Enjoy the silence. It won’t last.", "No exams on the books. Hold onto this feeling."],
    empty_assessments: ["No assessments yet. One score at a time.", "The grade book is quiet for now."],
    error_404: ["404 – Academic resource not found.", "The page you’re looking for has skipped class."],
    error_500: ["500 – The system needs a mental health break.", "Even the server has deadlines."],
    loading: ["Organizing the chaos…", "Consulting the academic gods…", "Saving your progress…"],
  };
  const fallback = "Your semester is moving forward.";
  const choose = (key) => {
    const choices = library[key];
    if (!choices?.length) return fallback;
    let previous = "";
    try { previous = sessionStorage.getItem(`404:last:${key}`) || ""; } catch (_) { /* storage may be disabled */ }
    const pool = choices.length > 1 ? choices.filter((message) => message !== previous) : choices;
    const selected = pool[Math.floor(Math.random() * pool.length)] || fallback;
    try { sessionStorage.setItem(`404:last:${key}`, selected); } catch (_) { /* message still works without storage */ }
    return selected;
  };
  document.querySelectorAll("[data-message]").forEach((element) => {
    const key = element.dataset.message;
    if (key === "productivity") {
      const progress = Number(element.dataset.progress || 0);
      element.textContent = progress >= 75 ? "You’re cooking. Keep going." : progress >= 35 ? "Steady progress. Deadline demons in retreat." : progress > 0 ? "Small steps, blud. We can recover." : "Start small. One task is enough to make a plan.";
    } else {
      element.textContent = choose(key);
    }
  });
  window.studentSurvivalMessage = choose;
})();
