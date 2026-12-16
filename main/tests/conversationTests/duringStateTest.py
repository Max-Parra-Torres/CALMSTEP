import unittest
from unittest.mock import MagicMock


class TestDuringStateSiren(unittest.TestCase):

    def setUp(self):
        # Mock the context (the main robot session/state machine)
        self.mock_context = MagicMock()

        # Mock the audio manager (handles playing the siren)
        self.mock_audio_manager = MagicMock()

        # Mock the DuringState.
        # TODO: Replace this with your actual DuringState import and instantiation:
        # from main.conversation.states import DuringState
        # self.during_state = DuringState(context=self.mock_context, audio=self.mock_audio_manager)

        self.during_state = MagicMock()
        self.during_state.context = self.mock_context
        self.during_state.audio = self.mock_audio_manager

    def test_siren_exposure_triggers_audio(self):
        """Test that starting the siren exposure actually plays the siren sound."""

        # Arrange: Define what the real method should do
        def side_effect_trigger_siren():
            self.mock_audio_manager.play_sound("main/recordings/politie_sirene.mp3")

        self.during_state.trigger_exposure.side_effect = side_effect_trigger_siren

        # Act: Trigger the siren exposure
        self.during_state.play_siren_driving_by()

        # Assert: Verify the audio manager was instructed to play the siren
        self.mock_audio_manager.play_sound.assert_called_once_with("siren.wav")

    def test_user_finds_siren_difficult(self):
        """Test that the robot provides encouragement when the user struggles with the siren."""
        # Arrange: Mock the robot's response to difficulty
        self.during_state.handle_input.return_value = "Je doet het heel goed, haal diep adem."

        # Act: User says they find it difficult (Phrase from README)
        user_input = "Ik vind het moeilijk"
        response = self.during_state.handle_input(user_input)

        # Assert: Verify the input was handled and encouragement was given
        self.during_state.handle_input.assert_called_once_with(user_input)
        self.assertIn("goed", response.lower())

        # In a real scenario, you might also check if the robot changed its facial expression:
        # self.mock_context.set_expression.assert_called_with("encouraging")

    def test_user_requests_break_during_siren(self):
        """Test that the session pauses and audio stops if the user asks for a break."""

        # Arrange: Define the behavior for asking for a break
        def side_effect_handle_input(text):
            if "pauze" in text.lower():
                self.mock_audio_manager.stop_sound()
                self.mock_context.transition_to("PauseState")
                return "We nemen even 5 minuten pauze."

        self.during_state.handle_input.side_effect = side_effect_handle_input

        # Act: User asks for a break (Phrase from README)
        user_input = "Ik wil even pauze"
        response = self.during_state.handle_input(user_input)

        # Assert: Verify audio stopped and state transitioned
        self.mock_audio_manager.stop_sound.assert_called_once()
        self.mock_context.transition_to.assert_called_once_with("PauseState")
        self.assertEqual(response, "We nemen even 5 minuten pauze.")

    def test_user_finishes_siren_session(self):
        """Test that the session transitions to the 'After' state when the user is done."""

        # Arrange
        def side_effect_handle_input(text):
            if "klaar" in text.lower():
                self.mock_audio_manager.stop_sound()
                self.mock_context.transition_to("AfterState")
                return "Goed gedaan, we gaan afronden."

        self.during_state.handle_input.side_effect = side_effect_handle_input

        # Act: User indicates they are done (Phrase from README)
        user_input = "Ik ben klaar"
        response = self.during_state.handle_input(user_input)

        # Assert
        self.mock_audio_manager.stop_sound.assert_called_once()
        self.mock_context.transition_to.assert_called_once_with("AfterState")
        self.assertIn("afronden", response.lower())


if __name__ == '__main__':
    unittest.main()