import { PrivateResumePage } from "./pages/PrivateResumePage";
import { privateResumePath } from "./lib/privateResume";
import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { RequireAuth } from "./auth/RequireAuth";
import { LoginPage } from "./pages/LoginPage";
import { CatalogPage } from "./pages/CatalogPage";
import { CoursePage } from "./pages/CoursePage";
import { LessonPage } from "./pages/LessonPage";
import { QuizPage } from "./pages/QuizPage";
import { QuestionsPage } from "./pages/QuestionsPage";
import { LessonTestPage } from "./pages/LessonTestPage";
import { TestsPage } from "./pages/TestsPage";
import { CheatsheetsPage } from "./pages/CheatsheetsPage";
import { CheatsheetPage } from "./pages/CheatsheetPage";
import { PythonAiInterviewPage } from "./pages/PythonAiInterviewPage";
import { pythonAiInterviewPath } from "./lib/pythonAiInterview";
import { HrScreeningPage } from "./pages/HrScreeningPage";
import { hrScreeningPath } from "./lib/hrScreening";
import { SettingsPage } from "./pages/SettingsPage";
import { ReviewPage } from "./pages/ReviewPage";
import { GlossaryPage } from "./pages/GlossaryPage";
import { GlossaryQuizPage } from "./pages/GlossaryQuizPage";
import { SlangPage } from "./pages/SlangPage";
import { DictLayout } from "./components/DictLayout";
import { AdminPage } from "./pages/AdminPage";
import { RoadmapPage } from "./pages/RoadmapPage";
import { AssistantPage } from "./pages/AssistantPage";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/assistant" element={<RequireAuth><AssistantPage /></RequireAuth>} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route path="/" element={<CatalogPage />} />
        <Route path="/roadmap" element={<RoadmapPage />} />
        {/* Glossary + Slang share a persistent tab shell (DictLayout). */}
        <Route element={<DictLayout />}>
          <Route path="/glossary" element={<GlossaryPage />} />
          <Route path="/slang" element={<SlangPage />} />
        </Route>
        <Route path="/glossary/quiz" element={<GlossaryQuizPage />} />
        <Route path="/slang/quiz" element={<GlossaryQuizPage kind="slang" />} />
        <Route path="/tests" element={<TestsPage />} />
        <Route path="/review" element={<ReviewPage />} />
        <Route path="/cheatsheets" element={<CheatsheetsPage />} />
        <Route path={pythonAiInterviewPath} element={<PythonAiInterviewPage />} />
        <Route path={hrScreeningPath} element={<HrScreeningPage />} />
        <Route path={privateResumePath} element={<PrivateResumePage />} />
        <Route path="/cheatsheets/:slug" element={<CheatsheetPage />} />
        <Route path="/progress" element={<Navigate to="/cheatsheets" replace />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/courses/:courseSlug" element={<CoursePage />} />
        <Route
          path="/courses/:courseSlug/lessons/:lessonSlug"
          element={<LessonPage />}
        />
        <Route
          path="/courses/:courseSlug/lessons/:lessonSlug/questions"
          element={<QuestionsPage />}
        />
        <Route
          path="/courses/:courseSlug/lessons/:lessonSlug/test"
          element={<LessonTestPage />}
        />
        <Route
          path="/courses/:courseSlug/lessons/:lessonSlug/quiz"
          element={<QuizPage />}
        />
        <Route
          path="/courses/:courseSlug/lessons/:lessonSlug/quiz/:questionId"
          element={<QuizPage />}
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
