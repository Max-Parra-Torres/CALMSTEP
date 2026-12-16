import unittest
import os
import shutil
import sys
import csv
import json
import datetime

# Add the project root to the path so we can import the main module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))
from main.conversation.conversation import ConversationManager, SessionState


class TestOnboardingState(unittest.TestCase):

    def setUp(self):
        """Runs before every test. Sets up the ConversationManager and a temporary user folder."""
        self.manager = ConversationManager()

        # Force the state to ONBOARDING for these tests
        self.manager.state = SessionState.ONBOARDING

        # Use a temporary directory for user data to avoid cluttering the real one during tests
        self.test_user_folder = "test_user_data_onboarding"
        self.manager.user_folder = self.test_user_folder
        if not os.path.exists(self.test_user_folder):
            os.makedirs(self.test_user_folder)

    def tearDown(self):
        """Runs after every test. Cleans up the temporary user folder."""
        if os.path.exists(self.test_user_folder):
            shutil.rmtree(self.test_user_folder)

    def test_initial_onboarding_question(self):
        print("Initial_onboarding_question_test starting...\n"
              f"Starting time: {datetime.datetime.now()}\n")
        """Test that the first interaction in ONBOARDING state returns the first question."""
        self.manager.onboarding_step = 0
        response = self.manager.generate_response("hallo")
        self.assertEqual(response, "Wat is je naam?")
        print(f"Initial_onboarding_question_test finished at {datetime.datetime.now()}")

    def test_onboarding_progression(self):
        print("Onboarding_progression starting...\n"
              f"Starting time: {datetime.datetime.now()}\n")
        """Test the progression of onboarding questions and data storage."""
        # Step 0 -> 1 (Answering Name)
        self.manager.onboarding_step = 0
        response = self.manager._handle_onboarding_state("Jan")
        self.assertEqual(response, "Wat is je leeftijd?")
        self.assertEqual(self.manager.user_data["name"], "Jan")
        self.assertEqual(self.manager.onboarding_step, 1)

        # Step 1 -> 2 (Answering Age)
        response = self.manager._handle_onboarding_state("30")
        self.assertEqual(response, "Wat is je fobie?")
        self.assertEqual(self.manager.user_data["age"], "30")
        self.assertEqual(self.manager.onboarding_step, 2)

        # Step 2 -> 3 (Answering Phobia)
        response = self.manager._handle_onboarding_state("Spinnen")
        self.assertEqual(response, "Hoe kalmeer je jezelf na een therapie sessie?")
        self.assertEqual(self.manager.user_data["phobia"], "Spinnen")
        self.assertEqual(self.manager.onboarding_step, 3)

        # Step 3 -> 4 (Answering Calm down method)
        response = self.manager._handle_onboarding_state("Ademhalen")
        self.assertEqual(response, "Waar ben je trots op?")
        self.assertEqual(self.manager.user_data["how-to-calm-down-after-session"], "Ademhalen")
        self.assertEqual(self.manager.onboarding_step, 4)

        # Step 4 -> 5 (Answering Proud of, finishing onboarding)
        response = self.manager._handle_onboarding_state("Mijn werk")
        self.assertEqual(response, "Bedankt! Ik heb je gegevens opgeslagen. Zeg 'start' om de sessie te beginnen.")
        self.assertEqual(self.manager.user_data["what-are-you-proud-of"], "Mijn werk")
        self.assertEqual(self.manager.onboarding_step, 5)

        # Check if state transitioned to BEFORE
        self.assertEqual(self.manager.state, SessionState.BEFORE)

        # Check if timing was saved
        self.assertIn("timing-of-session", self.manager.user_data)
        print(f"Onboarding_progression_test finished at {datetime.datetime.now()}.\n")

    def test_onboarding_csv_creation(self):
        print(f"Onboarding_csv_creation starting...\n")
        """Test that completing onboarding saves the data to a CSV file."""
        # Fast-forward to the last step
        self.manager.onboarding_step = 4
        self.manager.user_data = {
            "name": "Test",
            "age": "25",
            "phobia": "Hoogte",
            "how-to-calm-down-after-session": "Muziek"
        }

        # Answer the last question
        self.manager._handle_onboarding_state("Mijn hond")

        # Verify CSV file exists
        csv_path = os.path.join(self.test_user_folder, "user_data.csv")
        self.assertTrue(os.path.exists(csv_path))

        # Read CSV and verify contents
        with open(csv_path, 'r', newline='') as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["name"], "Test")
            self.assertEqual(rows[0]["what-are-you-proud-of"], "Mijn hond")
            self.assertIn("timing-of-session", rows[0])
        print(f"Test CSV has the following contents:\n"
              f"{json.dumps(rows, indent=4)}")

        print(f"Onboarding_csv_creation finished at {datetime.datetime.now()}.\n")

    def test_onboarding_already_finished(self):
        print(f"Onboarding_already_finished starting..."
              f"Starting time: {datetime.datetime.now()}\n")
        """Test behavior when onboarding is already finished but method is called."""
        self.manager.onboarding_step = 5
        response = self.manager._handle_onboarding_state("Extra antwoord")
        self.assertEqual(response, "We zijn al klaar met de kennismaking.")
        print(f"Onboarding_already_finished_test finished at {datetime.datetime.now()}.\n")


if __name__ == '__main__':
    unittest.main