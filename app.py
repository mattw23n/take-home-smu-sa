import streamlit as st
import pandas as pd
import re
from io import StringIO

# --- Core Processing Logic ---

def find_unavailable_rows(error_text: str) -> list[int]:
    """
    Extracts 1-based row numbers of unavailable bookings from the error text.
    Uses regex to find lines starting with '* Row N status:'.

    Args:
        error_text: The full error message pasted by the user.

    Returns:
        A list of 1-based row numbers (e.g., [3, 7, 12]).
    """
    unavailable_rows = []
    # Regex to find lines like "* Row 3 status:"
    # This is slightly more robust than a simple startswith check.
    regex = r'^\s*\* Row\s+(\d+)\s+status:' 
    
    for line in error_text.split('\n'):
        match = re.search(regex, line)
        if match:
            # match.group(1) is the captured row number
            try:
                row_number = int(match.group(1))
                unavailable_rows.append(row_number)
            except ValueError:
                continue
    return unavailable_rows

def process_bookings(data: pd.DataFrame, error_text: str):
    """
    Splits the booking data into available and unavailable based on the error text.
    Returns the two split DataFrames.
    """
    # 1. Find unavailable 1-based row numbers
    unavailable_rows = find_unavailable_rows(error_text)
    
    if not unavailable_rows:
        st.warning("No unavailable row numbers were found in the pasted error message. Please check the format.")
        return None, None
        
    st.info(f"Identified **{len(unavailable_rows)}** unavailable booking rows.")
    
    # 2. Convert 1-based row numbers to 0-based index locations for pandas
    # Row N in the CSV file corresponds to DataFrame index N-1 (since the header is not part of the data index).
    data_length = len(data)
    unavailable_indices = [row - 1 for row in unavailable_rows if row - 1 < data_length and row >= 1]
    
    # Remove duplicates and sort
    unavailable_indices = sorted(list(set(unavailable_indices)))
    
    if not unavailable_indices:
        st.error("Row numbers extracted were either invalid or out of range for the uploaded CSV data.")
        return None, None

    # 3. Split Data
    
    # Create a boolean mask: True for rows whose index is in the unavailable list
    mask = data.index.isin(unavailable_indices)

    # Unavailable data (rows where mask is True)
    unavailable_data = data[mask]
    
    # Available data (rows where mask is False)
    available_data = data[~mask]
    
    st.success(f"Processing complete! Available: **{len(available_data)}** rows | Unavailable: **{len(unavailable_data)}** rows.")

    return available_data, unavailable_data

# --- Streamlit App Layout ---

def main():
    st.set_page_config(page_title="Booking Error Splitter", layout="centered")
    
    st.title("CSV Booking Error Splitter")
    st.markdown("---")
    
    # --- Input Section ---
    
    # 1. Error Message Input
    error_text = st.text_area(
        "1. Paste the full error message here", 
        height=150,
        placeholder="Example:\n* Row 3 status: SOE/SCIS2 Seminar Room 2-8... being booked by another user.\n* Row 15 status: Lab 1 on 22 Jul is invalid...",
        key="error_input"
    )

    # 2. CSV File Upload
    uploaded_file = st.file_uploader(
        "2. Upload Original Booking Template (.csv)", 
        type="csv",
        key="csv_uploader"
    )
    
    st.markdown("---")

    # 3. Process Button
    if st.button("Process Bookings and Split Files", type="primary", width='stretch'):
        if not error_text or uploaded_file is None:
            st.error("Please paste the error message and upload the CSV file before processing.")
            return

        # Load CSV data
        try:
            # Read the uploaded file stream into a pandas DataFrame
            data = pd.read_csv(uploaded_file)
        except Exception as e:
            st.error(f"Error reading CSV file. Check file format: {e}")
            return
            
        # Process data and use a spinner for the progress indicator
        with st.spinner('Splitting data...'):
            available_df, unavailable_df = process_bookings(data, error_text)
        
        # Store results in session state for access by download buttons
        if available_df is not None:
            st.session_state['available_df'] = available_df
            st.session_state['unavailable_df'] = unavailable_df
        else:
            if 'available_df' in st.session_state: 
                del st.session_state['available_df']
            if 'unavailable_df' in st.session_state: 
                del st.session_state['unavailable_df']


    # --- Output/Download Section ---
    
    st.header("Download Results")
    
    if 'available_df' in st.session_state and 'unavailable_df' in st.session_state:
        available_df = st.session_state['available_df']
        unavailable_df = st.session_state['unavailable_df']
        
        st.markdown("**Processing DONE.** Your split files are ready to download.")

        col1, col2 = st.columns(2)

        # Download Available Bookings
        csv_available = available_df.to_csv(index=False).encode('utf-8')
        col1.download_button(
            label="Download AVAILABLE Bookings",
            data=csv_available,
            file_name='Available_Bookings.csv',
            mime='text/csv',
            type="primary",
            width='stretch',
        )

        # Download Unavailable Bookings
        csv_unavailable = unavailable_df.to_csv(index=False).encode('utf-8')
        col2.download_button(
            label="Download UNAVAILABLE Bookings",
            data=csv_unavailable,
            file_name='Unavailable_Bookings.csv',
            mime='text/csv',
            type="secondary",
            width='stretch',
        )
        
        st.subheader("AVAILABLE Bookings Preview:")
        st.dataframe(available_df.head(5), width='stretch')
        
        st.subheader("UNAVAILABLE Bookings Preview:")
        st.dataframe(unavailable_df.head(5), width='stretch')
        
    else:
        st.info("The download links will appear here after successful processing.")

if __name__ == '__main__':
    main()
