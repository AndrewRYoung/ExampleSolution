'''
Anonymized demonstration of scraper used to acquire job listing data from a particular organization

This is not complete. It's purpose is to show my process, allowing space for questions.
'''
import dataclasses
import datetime
import json
from time import sleep
import requests
from bs4 import BeautifulSoup, Tag

from lib import etl, common, JobListing

COMPANY_ID = 0

log_file_name = __name__[__name__.rfind(".")+1:]
logger = common.setup_logger(__name__, f"logs/{log_file_name}.log", 10)

class CompanyName(etl.ETL):
    number_of_pages = 1
    
    def __init__(self) -> None:
        super().__init__(COMPANY_ID)
               
    def __str__(self) -> str:
         return f"{super().__str__()} (CompanyName)"    
    
    def location_parser(self, jrow: Tag) -> list:
        parsed_locations = []
        location_separator = " | "
        location_part_separator = "-"
        # etc...
        return parsed_locations    
     
    def get_batch(self, page: int) -> list | None:
        """
        Retrieve a batch of job listings as a list of BeautifulSoup Tags/Elements
        """
        batch = None
        url = f"SOMEALTERNATEURL/page={page}" if page else "SOMEURL"
                     
        with requests.get(url) as response:            
            if not response.ok:
                return batch
                                  
            soup = BeautifulSoup(response.content, "lxml")
        
        if soup == None or soup.is_empty_element:
            return batch
        
        if page == 0:
            """
            Find the number of pages to scrape. It will look like this:
            
                <h2 class="class1 class2">
                    Search Results
                    Page 1 of 5 
                </h2>                
            """
            classes = ["class1", "class2"]
            find_number_of_pages = lambda tag: tag.name=="h2" and "class" in tag.attrs and all(class_name in tag["class"] for class_name in classes)
            number_of_pages_container = soup.find(find_number_of_pages)
            if number_of_pages_container:
                number_of_pages_text = number_of_pages_container.text.strip()
                number_of_pages_text_parts = number_of_pages_text.split(" of ")
                if len(number_of_pages_text_parts) > 1:
                    self.number_of_pages = int(number_of_pages_text_parts[1])

        job_listitem_classes = ["Class3", "class4", "class7", "class41"]
        find_job_listitem_elements = lambda tag: tag.name=="div" and "class" in tag.attrs and all(class_name in tag["class"] for class_name in job_listitem_classes)
        job_listitem_elements = soup.find(find_job_listitem_elements)
            
        if job_listitem_elements:            
            batch = job_listitem_elements.find_all("div", class_="SomeClassIdentifier")        

        return batch
             
    def get_listings_raw(self) -> None:
        """
            Get the data found when searching on job board as a list of listings 
            and extract the important data
        """ 
        joblist_rows = []
        page = 0 # The first page does not have a page number in the url, so this will trigger gathering the number of pages available
        joblist_rows = self.get_batch(page)
        
        ids_visited = set() # its possible for something like the last listing on a page to be the first listing of the next page, which is not something we want
        while joblist_rows:
            for jrow in joblist_rows:
                tdata = JobListing()
                
                tdata.company_listing_id = jrow.find(lambda tag: tag.name=="div") # and etc etc...
                
                if tdata.company_listing_id in ids_visited:
                    del tdata
                    continue
                ids_visited.add(tdata.company_listing_id)
                
                tdata.job_title = jrow.find("h3").text.replace("\n", "")
                #... etc. Find the rest of the pertinent data
                
                self.listing_data.append(dataclasses.asdict(tdata))

            print(f"going to sleep... (page {page} done)")
            sleep(5)
            print("waking up")
            page += 1
            if page < self.number_of_pages:
                joblist_rows = self.get_batch(page)
            else:
                break
            
    def get_descriptions_raw(self) -> None:
        """
            This one is tricky: The post dates supplied with the user facing url are unreliable, but 
            the response to the mobile url request has more reasonable data.

            To retrieve all data needed, including the object which contains the correct post date, use this style request url:
            
            https://CompanyDomain.ATSName.com/jobs/{listing["company_listing_id"]}/job?mobile=true&needsRedirect=false
            
            Said specific object can be found within the body, then within the first script element,
            in which there will be a list containing a single json-style object named hiddenData,
            in which there is a dictionary with key "job" which has an attribute "postedDate" which should give the correct
            date. 
            
            it looks like this for reference (next comment block):
            
            <script type="text/javascript">
                    hiddenData = [{
                        "hasVideo": "no",
                        "instance": {
                            "id": "an_id",
                            "type": "careers"
                        },
                    ...,
                        "job": {
                            "positionType": "Senior/Professional",
                            "location": {
                            ...,
                            "category": "Operations",
                            "postedDate": "2025-07-23" <--------------- HERE
                        }
                    }];
                </script>                        
                
        The description as html is found within the responses content as well (not in the object described above), so there is no need to add another request.

        """
        listings = self.get_staged_listings()
        
        find_description = lambda tag: tag.name=="script" and "type" in tag.attrs and tag["type"]=="application/ld+json"
        for listing in listings:
            description = ""            
            url = "SOMEURL"
            with requests.get(url) as response:
                if not response.ok:
                    logger.error(f"Response from {listing["description_url"]} was {response} - the reason was {response.reason}")
                    print(f"going to sleep... Did not get description from ({listing["description_url"]})")
                    sleep(5)
                    print("waking up")
                    continue
                
                soup = BeautifulSoup(response.content, "lxml")
            if soup == None or soup.is_empty_element:
                    logger.error(f"Response from {listing["description_url"]} was {response} - the reason was {response.reason}")
                    print(f"going to sleep... Did not get description from ({listing["description_url"]})")
                    sleep(5)
                    print("waking up")
            
            # find the date 
            try:
                body_element = soup.find("body")
                target_element = body_element.find("script")
                target_content = target_element.contents[0]
                # parse the contents for the object
                obj_str =  target_content.split("[", 1)[1]                
                obj_str = obj_str.rsplit("]", 1)[0]
                json_data = json.loads(obj_str)
                post_date = datetime.datetime.fromisoformat(json_data['job']['postedDate']).date()            
            except Exception as err:
                logger.error(err)
                print("There was an error. See Logs")
                continue
            
            # find the description
            job_content = soup.find("div", class_="description")
            #...
            description = str(job_description_soup)
            
            self.job_descriptions.append({"description": description, "post_date": post_date, "company_listing_id": listing["company_listing_id"]})
            
            print(f"going to sleep... ({url})")
            sleep(5)
            print("waking up")
        