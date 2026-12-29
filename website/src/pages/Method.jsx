import { Link } from 'react-router'

const CODE = 'https://github.com/Azu06FTW/Virginia_Grid_Analyzer'

export default function Method() {
  return (
    <>
      <h1>How does this work?</h1>
      <p className="lead">
        This site collects public electricity and weather data, checks it, and measures how demand
        is changing in Dominion&rsquo;s zone. This page explains where the numbers come from and
        what they cannot tell you.
      </p>

      <section className="card">
        <h2>Words used here</h2>
        <dl className="words">
          <dt>Demand</dt>
          <dd>How much electricity is used. It is counted for each hour.</dd>
          <dt>Megawatthour (MWh)</dt>
          <dd>The unit of electricity on this site: one million watts, used for one hour.</dd>
          <dt>PJM</dt>
          <dd>The grid that serves all or part of 13 states and Washington, D.C.</dd>
          <dt>Zone</dt>
          <dd>One utility&rsquo;s part of PJM. Dominion&rsquo;s zone is one of 20 compared here.</dd>
          <dt>Base load</dt>
          <dd>The level that demand stays above 95% of the time.</dd>
        </dl>
      </section>

      <section className="card">
        <h2>Where the data comes from</h2>
        <table className="text-table">
          <thead><tr><th>Source</th><th>What is used</th></tr></thead>
          <tbody>
            <tr>
              <th scope="row">
                <a href="https://www.eia.gov/electricity/gridmonitor/">
                  U.S. Energy Information Administration (EIA)
                </a>
              </th>
              <td>Hourly demand for PJM and its zones, power made by fuel, and PJM&rsquo;s forecast</td>
            </tr>
            <tr>
              <th scope="row"><a href="https://open-meteo.com/">Open-Meteo</a></th>
              <td>Hourly temperatures for nine cities</td>
            </tr>
            <tr>
              <th scope="row"><a href="https://www.weather.gov/">National Weather Service</a></th>
              <td>Weather alerts. Collected, but not shown on this site yet</td>
            </tr>
          </tbody>
        </table>
        <p className="note">Electricity and temperatures go back to January 2019.</p>
      </section>

      <section className="card">
        <h2>From the source to this page</h2>
        <ol>
          <li><strong>Collect.</strong> Every hour, a program asks each source for the last 3 days.
            Once a day it asks for the last 35, because zone demand can arrive late.</li>
          <li><strong>Keep the originals.</strong> Every reply is saved and never edited.</li>
          <li><strong>Clean.</strong> Once a day, the replies become tables with one row per hour.
            If a value was sent more than once, the newest is used.</li>
          <li><strong>Test.</strong> If any test fails, nothing new is published.</li>
          <li><strong>Publish.</strong> The results are saved as small files that this site
            reads.</li>
        </ol>
        <p>
          The latest results are on the <Link to="/data-health">data health page</Link>, and all of
          the code is <a href={CODE}>on GitHub</a>.
        </p>
      </section>

      <section className="card">
        <h2>What happens to bad values</h2>
        <p>
          Some values from the source cannot be right. They are kept and marked, and left out of
          totals and charts. No missing value is filled in with a guess. A demand value is marked
          when it is:
        </p>
        <ul>
          <li>empty, zero or below zero</li>
          <li>over 3 times the usual level of that month, or a sudden jump there and back</li>
          <li>exactly the same for 6 hours or more</li>
          <li>on a short list of errors that were checked by hand</li>
        </ul>
      </section>

      <section className="card">
        <h2>How the weather is taken out</h2>
        <p>
          Hot and cold days need more electricity. To see growth that is not caused by temperature,
          each day is compared with days of 2019 that were just as warm or cold. An example:
        </p>
        <ol>
          <li>Tuesday, July 15, 2025 averaged 78.9&deg;F in Dominion&rsquo;s zone.</li>
          <li>The 10 weekdays of 2019 closest to that temperature used 13,520 MWh per hour on
            average. That is the estimate.</li>
          <li>July 15, 2025 really used 17,837 MWh per hour, which is 31.9% more in the same
            heat.</li>
        </ol>
        <p>
          This is done for every day and averaged for each year. The result is
          on <Link to="/demand-growth">the demand growth page</Link>.
        </p>
      </section>

      <section className="card">
        <h2>What these numbers cannot tell you</h2>
        <ul>
          <li><strong>Why demand grew.</strong> The data has totals, not customers. The pattern
            fits data centers, but does not prove it.</li>
          <li><strong>What is happening right now.</strong> The site updates once a day, and zone
            demand arrives a day or more late.</li>
          <li><strong>Exact local weather.</strong> Temperatures come from a weather model. They
            differ from airport readings by 2 to 3&deg;F on average. Three cities stand for all of
            Dominion&rsquo;s zone: Northern Virginia, Richmond and Norfolk.</li>
          <li><strong>Very late corrections.</strong> If EIA changes a value after more than 35
            days, this site does not see it.</li>
          <li><strong>Whether the original meters were right.</strong> The checks show that the
            numbers match EIA&rsquo;s, not that EIA&rsquo;s are perfect.</li>
        </ul>
      </section>
    </>
  )
}
