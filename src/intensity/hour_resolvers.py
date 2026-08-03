

from datetime import date, timezone, timedelta, datetime
from statistics import mode
import numpy as np
import math

from src.intensity.cache import get_intensity
from src.intensity.fetch import IntensityDataPoint

OPTIMAL_SEARCH_HOURS = 48  # How many hours before the given hour to search for the optimal hour to use for the temporal groups
FORECAST_MAX_NMAE = 0.3  # Normalized Mean Absolute Error, as a fraction of the average carbon intensity of the grid
FORECAST_RHO_NOISE = 0.9  # rho value for the forecast AR1 error sequence
HISTORICAL_SEARCH_WEEKS = 4  # How many weeks before the given date to search for the historical data to use for the temporal groups


def resolve_optimal_times(hour: int, date: date, country: str, intensities: list[IntensityDataPoint] | None = None):
    # Define the optimal hours to use for each temporal group based on the provided hour.
    # How do we determine this? For now, let's use the naive approach: Fetch the carbon intensities, and look for the lowest intensity hour.
    # Limit the search to 48 hours beforehand, as to not explode the search space.
    # Steps to take in this function:
    # 1. Fetch the carbon intensities for the stored date & country (assume diurnal is used with the stored country value!)
    # 2. Find the lowest intensity hour in the range of [hour-48, hour] (or whatever range is reasonable)
    # 3. Return the optimal hours for these temporal groups.

    if intensities is None:
        from_date = datetime(date.year, date.month, date.day, hour, tzinfo=timezone.utc)  # The stored date at the provided hour
        until_date = from_date - timedelta(hours=OPTIMAL_SEARCH_HOURS)  # 48 hours before the stored date
        intensities = get_intensity(country, from_date=from_date, until_date=until_date).data  # Fetch the intensity data for the given country and date range
    else:
        assert intensities[0].timestamp > intensities[-1].timestamp, "timestamps of intensities should be decreasing!"

    lowest_intensity = intensities[0].intensity
    optimal_hour = intensities[0].timestamp  # Default to the 'current' hour if no lower intensity is found
    iteration = intensities[1:]  # Start from the second element, as the first is already considered
    for intensity in iteration:
        if intensity.intensity < lowest_intensity:
            lowest_intensity = intensity.intensity
            optimal_hour = intensity.timestamp

    offset_time: timedelta = (intensities[0].timestamp - optimal_hour)
    offset_hour: int = int(offset_time.total_seconds() / 3600)  # Convert to hours

    # Return the optimal hours for the temporal groups, with the real-time hour being the provided hour
    hours = [hour, hour - offset_hour, hour - offset_hour]  # For now, just return the same optimal hour for all temporal groups. This can be improved later based on more sophisticated logic.

    return hours

def resolve_historical_times(hour: int, date: date, country: str):
    # General idea: Fetch historical data for HISTORICAL_SEARCH_WEEKS and find the most optimal hour using a mode function
    # Search through the historical data day by day, as that is also how the scheduling is done

    until_date = datetime(date.year, date.month, date.day, 0, tzinfo=timezone.utc)
    from_date = until_date - timedelta(weeks=HISTORICAL_SEARCH_WEEKS)
    intensities = get_intensity(country, from_date=from_date, until_date=until_date)

    # Traverse through the historical data day by day, and find the most optimal hour using a mode function
    optimal_hours = []
    day_diff = timedelta(days=1)

    range_from_date = until_date - day_diff
    for _ in range(0, HISTORICAL_SEARCH_WEEKS * 7):
        # Get slice to search
        bin = intensities.get_slice(range_from_date, until_date)

        # Update dates for next iteration
        until_date = range_from_date
        range_from_date = range_from_date - day_diff

        # Continue if the slice is None or doesn't contain 24 hours of data exactly
        if not bin or len(bin) != 24:
            continue

        # Find optimal hour and append it to the list
        optimal_hour = -1
        lowest_intensity = float('inf')
        for intensity in bin:
            if intensity.intensity < lowest_intensity:
                lowest_intensity = intensity.intensity
                optimal_hour = intensity.timestamp.hour
        optimal_hours.append(optimal_hour)

    optimal_hour = mode(optimal_hours)  # Find the most common optimal hour across all bins

    return [hour, optimal_hour, optimal_hour]  # For now, just return the same optimal hour for all temporal groups. This can be improved later based on more sophisticated logic.

def resolve_forecast_times(hour: int, date: date, country: str) -> list[int]:
    # As an example, I've taken the forecast from electricitymaps, which they detail in their blog:
    # https://www.electricitymaps.com/resources/publications/behind-the-forecasts-(part-2)-how-we-built-an-engine-to-predict-the-future-of-electricity-grids
    # From the figure, you can see they target a maximum nMAE of 0.3 (for Lithuania), which can give us more info about their MAE if we know the normalization factor.
    # (forget about this:) Since we know the average carbon intensity of the Lituanian grid (in 2024) to be 139 gCO2eq/kWh: https://www.nowtricity.com/country/lithuania/, we know that 0.3 * 139 = 41.7 gCO2eq/kWh, which is the MAE.


    # So what does this function need to do? A few steps:
    # 1. Create forecasted carbon intensity data from the actual data, and given nMAE
    # 2. Use forecasted data to detrmine the optimal hours for the temporal groups, similar to how it's done in the _resolve_optimal_times function.
    # 3. Return the optimal hours for the temporal groups, with the real-time hour being the provided hour.

    # 1: Create forecasted carbon intensity data from the actual data, and given nMAE
    # 1.1 Fetch the true data for the real-time date/hour, and the day before it
    from_date = datetime(date.year, date.month, date.day, hour, tzinfo=timezone.utc)  # The stored date at the provided hour
    until_date = from_date - timedelta(hours=OPTIMAL_SEARCH_HOURS)  # Since we're using the optimal search function
    intensity_response = get_intensity(country, from_date=from_date, until_date=until_date)
    true_intensities: list[IntensityDataPoint] = intensity_response.data  # Fetch the intensity data for the given country and date range
    intensities = np.array([intensity.intensity for intensity in true_intensities])  # Convert to numpy array for easier manipulation

    # 1.2: derive the variables needed for the standard deviation
    sigma_z = 0.1  # Arbitrary standard deviation: will be rescaled after
    sigma_small_z = sigma_z * math.sqrt(1 - FORECAST_RHO_NOISE**2)  # Standard deviation of the white noise component

    # 1.3: Create an array of errors (as AR(1) sequence), sampled from a normal distribution with mean 0 and standard deviation sigma,
    # and add them to the true intensities to create the forecasted intensities.
    log_errors = np.zeros_like(intensities)
    seed = sum(map(lambda x: ord(x), date.isoformat())) * hour  # Seed the random number generator with the sum of the ASCII values of the date string, to ensure reproducibility for the same date
    rng = np.random.default_rng(seed=seed)

    log_errors[0] = rng.normal(0, sigma_z)
    for i in range(1, len(log_errors)):
        log_errors[i] = FORECAST_RHO_NOISE * log_errors[i - 1] + rng.normal(0, sigma_small_z)

    # Make preliminary forecasted intensities by adding the errors to the true intensities
    exp = np.exp(log_errors)
    forecasted_intensities = intensities * exp

    # 1.4: Adjust nMAE of synthetic forecast into desired nMAE, by rescaling the errors
    normalization_factor = sum(map(float, true_intensities)) / len(true_intensities)  # Average carbon intensity of the grid over the fetched data
    target_nmae = rng.uniform(0.1, FORECAST_MAX_NMAE)
    current_nmae = np.mean(np.abs(forecasted_intensities - intensities)) / normalization_factor

    scaling_factor = target_nmae / current_nmae
    # TODO: fix assumption that e^z is approximately 1+z for small z, dunno how large becomes in this model :shrug:
    log_errors *= scaling_factor
    forecasted_intensities = intensities * np.exp(log_errors)

    # 1.5? Turn forcasted intensities back into IntensityDataPoints to give to _resolve_optimal_times function, which expects a list of IntensityDataPoints
    forecasted_intensities = [IntensityDataPoint(timestamp=intensity.timestamp, intensity=float(forecasted_intensities[i]), generation_mix = {}, is_estimated = True) for i, intensity in enumerate(true_intensities)]

    # Debugging prints:
    # print(f"Forecasted intensities: {forecasted_intensities.tolist()}")
    # diff = np.diff(forecasted_intensities)
    # print(f"max jump = {np.max(diff)}, min jump = {np.min(diff)}, mean jump = {np.mean(diff)}, std jump = {np.std(diff)}")
    # nmae_forecasted = np.mean(np.abs(forecasted_intensities - intensities)) / np.mean(intensities)
    # print(f"target nMAE: {target_nmae}, nMAE (forecasted): {nmae_forecasted}, nMAE forecasted pre-scaling: {current_nmae}, scaling factor: {scaling_factor}")
    # print(f"nMAE offset: {target_nmae - nmae_forecasted}, nMAE offset pre-scaling: {target_nmae - current_nmae}")

    # 2: Use forecasted data to determine the optimal hours for the temporal groups, similar to how it's done in the _resolve_optimal_times function.
    hours = resolve_optimal_times(hour, date, country, forecasted_intensities)
    # if hour == 0 and date.day == 1:
    #     opt_index = (hour - hours[1]) * -1  # Don't ask, it's correct
    #     print(f"Forecasted optimal hours for {date} at hour {hour}: {hours}, with true intensity: {true_intensities[opt_index]}")

    return hours
