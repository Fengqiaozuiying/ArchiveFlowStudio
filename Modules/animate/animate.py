import time
import random

# define the type of the animate
animateType = [(0, [" ", "><('>", "><>"]), (0, [".", ".!|.|!.", ".!|.|!."]),
               (0, ["_", "_.--._", "_.-*-._"]),
               (0, ["-", "\\(^o^)/", "/(-.-)\\"]), (0, ["/", "2", "B"]),
               (0, ["-", ">o<", "<->"]), (1, [" ", "^[o_o]^", "*[-_-]*"]),
               (1, [" ", "(*' v')", "('v '*)"]),
               (1, [" ", "~~(ToT)", "(ToT)~~"]),
               (1, [" ", "(๑´ڡ`๑)", "(๑´ڡ`๑)"]),
               (1, [" ", "( `(00)`)", "(`(00)` )"]),
               (1, [" ", "'^( )^'", "'^( )^'"]), (1, [" ", "(@.@)", "(-.-)"]),
               (2, [" ", "><('>", "<')><"]), (2, [" ", ">----<>", "<>----<"]),
               (2, ["_", "^^ ^", "^ ^^"])]


class animate:

    def __init__(self, len1=25, len2=12):
        """Initialize the animation class instance
        
        Creates an animation object for generating progress bar and auxiliary animation effects.
        The class randomly selects a preset animation type and sets animation dimensions based on parameters.
        
        Args:
            len1 (int): Length of the progress bar animation in characters, default is 25
            len2 (int): Length of the auxiliary animation in characters, default is 12
        """
        # Randomly select an animation type index from the predefined animateType list
        ty = random.randint(0, len(animateType) - 1)

        # part1 - Set progress bar animation parameters
        self.len1 = len1  # Set progress bar length

        # part2 - Set auxiliary animation parameters
        # Get the corresponding animation type and character sequence from the preset list
        self.type, self.s = animateType[ty]
        self.len2 = len2  # Set auxiliary animation length

        # Call reset method to initialize all animation state variables
        self.reset()

    def reset(self):
        """Reset animation state, initializing all progress and animation parameters
        
        This method is called when animation starts or needs to restart, resetting all state 
        variables and preparing for a new animation sequence.
        """
        # Record animation start time for duration calculation in timetake method
        self.zipstartT = time.perf_counter()

        # part1 - Progress bar animation parameter initialization
        self.loca = 0  # Current position of the arrow in the progress bar
        self.dire1 = 1  # Arrow movement direction (1 for right, -1 for left)

        # part2 - Auxiliary animation parameter initialization
        self.i = 0  # Animation frame counter
        # Randomly set trigger point to control animation switching in mode1
        self.trig = random.randint(len(self.s) + 4, self.len2)

        # Set different direction controls and buffers based on animation type
        if self.type == 0:  # Type 0: Random switching animation
            self.dire2 = [1]
            self.buf = [["", ""]]
        elif self.type == 1:  # Type 1: Moving animation
            self.dire2 = [1]
            self.buf = [[self.s[1], ""]]
        elif self.type == 2:  # Type 2: Bidirectional alternating animation
            self.dire2 = [1, -1]
            self.buf = [[self.s[1], ""], ["", ""]]

        # Initialize base character buffer filled with default characters (self.s[0])
        # Array length matches dire2, each element initialized with len2 default characters
        self.bb = len(self.dire2) * [self.s[0] * self.len2]

    def next1(self, progress) -> str:
        """Generate progress bar animation with a moving arrow
        
        Creates and returns a string representation of a progress bar with a moving arrow indicator.
        The arrow moves within the progress bar and changes direction when reaching boundaries.
        
        Args:
            progress (int): Current progress percentage (-1 indicates no progress information)
            
        Returns:
            str: Formatted progress bar string with moving arrow indicator, or empty string if no progress
        """
        # Return empty string if no progress information is available
        if progress == -1: return ""

        # Calculate the length of completed portion based on percentage of total length
        prog = int(progress / 100 * self.len1)

        # Create base progress bar string: filled with █ for completed portion, spaces for remaining
        a = '█' * prog + " " * (self.len1 - prog)

        # Insert moving arrow indicator at current position (arrow character depends on direction)
        # ->< contains left arrow (<) and right arrow (>) characters
        a = a[0:self.loca] + "-><"[self.dire1] + a[self.loca + 1:]

        # Determine if arrow needs to change direction:
        # 1. When arrow reaches the end of progress bar
        # 2. When arrow would move into completed area
        if self.loca + self.dire1 >= self.len1 or self.loca + self.dire1 < prog:
            self.dire1 *= -1  # Reverse movement direction (1 becomes -1, -1 becomes 1)
        else:
            self.loca += self.dire1  # Move arrow in current direction

        # Return progress bar with left boundary
        return "|" + a

    def _judge(self):
        """
        Core animation judgment logic that implements different frame animation effects based on animation type
        
        According to the predefined animation type (self.type), executes corresponding animation frame update logic:
        - type 0: Randomly switches between different character patterns
        - type 1: Implements left-right character pattern movement effect
        - type 2: Implements alternating display of character patterns at different positions
        
        This method is called by next2() to determine and update animation state during each frame update
        """
        # Animation Type 0: Randomly switch between different strings
        if self.type == 0:
            # Execute switching when counter i reaches trigger point trig
            if self.i % self.trig == 0:
                # 50% probability to randomly select s[1] or s[2]
                if random.randint(0, 1) == 0:
                    self.buf[0][0] = self.s[1]  # Set to 1st special character
                else:
                    self.buf[0][0] = self.s[2]  # Set to 2nd special character
                # Reset counter and set new random trigger point
                self.i = 0
                # Trigger point range: minimum is character length + 4, maximum is animation length
                self.trig = random.randint(
                    max(len(self.s[1]), len(self.s[2])) + 4, self.len2)

        # Animation Type 1: Implement left-right movement effect
        elif self.type == 1:
            # After initial delay (len2), execute switching every (len2-len(s[1])) frames
            if self.i >= self.len2 and (self.i - self.len2) % (
                    self.len2 - len(self.s[1])) == 0:
                # Construct different display content based on movement direction (dire2)
                if self.dire2[0] == 1:  # Moving right
                    # Fill left side with whitespace characters, display special character on right
                    self.bb = [
                        self.s[0] * (self.len2 - len(self.s[2])) + self.s[2]
                    ]
                else:  # Moving left
                    # Display special character on left, fill right side with whitespace characters
                    self.bb = [
                        self.s[1] + self.s[0] * (self.len2 - len(self.s[1]))
                    ]
                # Reverse movement direction
                self.dire2[0] *= -1

        # Animation Type 2: Implement alternating display of character patterns at different positions
        elif self.type == 2:
            # After initial delay (len2), display s[2] at position 1 every (2*len2) frames
            if (self.i - self.len2) % (2 * self.len2) == 0:
                self.buf[1][1] = self.s[2]
            # After initial delay (len2), display s[1] at position 0 every (len2) frames
            elif (self.i - self.len2) % (2 * self.len2) == self.len2:
                self.buf[0][0] = self.s[1]

    def next2(self) -> str:
        """
        Generates the next frame of the secondary animation string
        
        This method creates a dynamic animated string based on the current animation state:
        1. Updates the animation state using _judge()
        2. Constructs a base string filled with default characters
        3. Processes each animation line according to its movement direction
        4. Builds the final output by combining characters from multiple sources
        5. Increments the frame counter and returns the formatted animation
        
        Returns:
            str: Formatted animated string with left boundary character
        """
        # Update animation state using the core judgment logic
        self._judge()

        # Create base string filled with default characters (self.s[0]) of specified length
        b = self.s[0] * self.len2

        # Process each animation line based on its movement direction
        for j, d in enumerate(self.dire2):
            # Handle rightward movement (direction = 1)
            if d == 1:
                # Update the display buffer:
                # - Prepend default character if buffer is empty, otherwise take last character from buffer
                # - Remove the last character from the display buffer to simulate movement
                self.bb[j] = (self.s[0] if self.buf[j][0] == "" else
                              self.buf[j][0][len(self.buf[j][0]) -
                                             1]) + self.bb[j][0:-1]
                # Remove the processed character from the input buffer
                self.buf[j][0] = self.buf[j][0][:-1]

            # Handle leftward movement (direction = -1)
            elif d == -1:
                # Update the display buffer:
                # - Remove the first character to simulate movement
                # - Append default character if buffer is empty, otherwise take first character from buffer
                self.bb[j] = self.bb[j][1:] + (self.s[0] if self.buf[j][1]
                                               == "" else self.buf[j][1][0])
                # Remove the processed character from the output buffer
                self.buf[j][1] = self.buf[j][1][1:]

            # Merge characters from the current display buffer into the final output string
            for k in range(self.len2):
                # Use character from display buffer if it's not default, otherwise keep original character
                b = b[0:k] + (self.bb[j][k] if self.bb[j][k] != self.s[0] else
                              b[k]) + b[k + 1:]

        # Increment frame counter for next animation cycle
        self.i += 1

        # Return the final animated string with left boundary character
        return "|" + b

    def timetake(self):
        """
        Calculates and formats the elapsed time since the animation started
        
        This method computes the total time elapsed since the animation was initialized
        (using the zipstartT timestamp), then formats it into a human-readable HH:MM:SS format.
        
        Returns:
            str: Formatted time string in the format "<HH:MM:SS>"
        """
        # Calculate elapsed time in seconds using high-resolution performance counter
        # Subtract the start time (zipstartT) from current performance counter value
        timing = time.perf_counter() - self.zipstartT

        # Format the elapsed time into HH:MM:SS format with leading zeros
        # - Hours: integer division by 3600 seconds
        # - Minutes: modulo 3600 then integer division by 60
        # - Seconds: modulo 60
        timetake = f"<{int(timing//3600):02d}:{int(timing%3600//60):02d}:{int(timing%60):02d}>"

        # Return the formatted time string enclosed in angle brackets
        return timetake


if __name__ == "__main__":
    ani = animate(25, 12)
    for i in range(100):
        print(ani.timetake() + ani.next1(i) + ani.next2() + "|", end="\r")
        time.sleep(0.15)
