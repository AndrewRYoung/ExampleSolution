# ExampleSolution
Scraping job listing data from a source that appears to be responding with garbage post dates, and how to get the correct dates
## Objective
Scrape company job listings for the following
* Job Title
* **Job post date**
* Job Location(s)
* Job Salary or Pay Range (if available)
* Job Description URL
* Job listing id as specified by post

## General algorithm for retrieving data for lake
```
    job_data = []

    with requests.get(url, headers, params, etc) as response:                //request list if available jobs (could be multiple pages so this could be in a loop as well)
    soup = BeautifulSoup(response, library)

    job_list = soup.find(lambda tag: name=='div' and ... etc)

    for job in job_list:                                                   //parse available data from those requests:
    data = dict()
    data['title'] = parse(title from response)
    data['description_url'] = parse(description url from response)
    data['post_date'] = parse(post date from response)
    etc.
    job_data += [data]

    prepped_job_data = do_light_cleaning(job_data)

    put_in_stage(prepped_job_data)  

    staged_jobs = get_stage_data()
    for job in staged_jobs:
    with requests.get(job['description_url']) as response:
        soup = BeautifulSoup(response, library)
    description = soup.find(lambda tag: name=='div' and ... etc)
    put_description(job, description)
```

  
## Problems and Solutions
### Problem 1
This particular company uses a popular ATS (Applicant Tracking System) which serves sought job listings to iframes within the company's careers search pages, and are somewhat locked down, which means it is not enough to simply 
* request the url and parse from plain html response; data is loaded into an iframe within the page **AFTER IT IS LOADED**, so the response is just the general page structure, not the job data
* make an API call with requests for the json data; the data is preloaded into the html that is rendered into the iframe
#### Ideas, Options, and Solution
* Use a 'testing' tool like Puppeteer which acts sort of like a human using a browser ie waits for pages to load, grabs particular elements, etc
    * I avoid using these tools because its not effeicient/is slow, creates a lot of bulk within my scrapers and ETL tools, and adds a thick layer of abstraction. I haven't found this necessary (yet)
* Find the requests for the HTML page rendered into the iframe instead of requesting the entire page and parse data with BeautifulSoup
    * This works (this time)! It's fast and the only part with any complexity is finding the right path to sought data within the response html (which you would probably have to do with Puppeteer anyway)
### Problem 2
* This company chooses not to display the date on which jobs are posted. For my purposes, this is an integral part of the data, as I do not wish to drive my users/customers to stale job listings.
#### Ideas, Options, and Solution
* **Search for dates within the HTML**: I find 2 dates on each description page (within a json-like object within a script element) to begin with: a sunset date over a year in the future (not useful) and a 'datePosted'. After running the scrapers and running some queries, I notice that the hundreds of listings all had the same 'datePosted' value, which is about 2 years in the past, so I suspect I have found dummy data.
    * Suffice it to say we know the date will fall into a roughly 2 week period ending on the scrape date
* **Investigate network transfers**: I search the files sent from the site to my browser for other dates and find one that has a reasonable post date, but the object in which I found it was not present anywhere else. I could not request the file directly. 
* **Investigate the file in which date is found**: There are many links which request various files and data, so I look over the ones that have something in common with date object.
* **Notice patterns, while looking out for anomalies**: One link that did not have an obvious relation to my goal, but stuck out to me was a link to the *mobile* version of the job description page. *Eureka.* Not only does the response to this URL include the date I was after, it also had the rest of the data from the description page that I needed, aleviating the need for a second request per description.

